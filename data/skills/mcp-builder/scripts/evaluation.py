"""MCP Server Evaluation Harness

This script evaluates MCP servers by running test questions against them
through any OpenAI-compatible chat completions endpoint.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import time
import traceback
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from connections import create_connection
from evaluation_card import write_evaluation_card

# Model turns one task may take before the run gives up on it.
MAX_TURNS = 25

EVALUATION_PROMPT = """You are an AI assistant with access to tools.

When given a task, you MUST:
1. Use the available tools to complete the task
2. Provide summary of each step in your approach, wrapped in <summary> tags
3. Provide feedback on the tools provided, wrapped in <feedback> tags
4. Provide your final response, wrapped in <response> tags

Summary Requirements:
- In your <summary> tags, you must explain:
  - The steps you took to complete the task
  - Which tools you used, in what order, and why
  - The inputs you provided to each tool
  - The outputs you received from each tool
  - A summary for how you arrived at the response

Feedback Requirements:
- In your <feedback> tags, provide constructive feedback on the tools:
  - Comment on tool names: Are they clear and descriptive?
  - Comment on input parameters: Are they well-documented? Are required vs optional parameters clear?
  - Comment on descriptions: Do they accurately describe what the tool does?
  - Comment on any errors encountered during tool usage: Did the tool fail to execute? Did the tool return too many tokens?
  - Identify specific areas for improvement and explain WHY they would help
  - Be specific and actionable in your suggestions

Response Requirements:
- Your response should be concise and directly address what was asked
- Always wrap your final response in <response> tags
- If you cannot solve the task return <response>NOT_FOUND</response>
- For numeric responses, provide just the number
- For IDs, provide just the ID
- For names or text, provide the exact text requested
- Your response should go last"""


def parse_evaluation_file(file_path: Path) -> list[dict[str, Any]]:
    """Parse XML evaluation file with qa_pair elements."""
    try:
        tree = ET.parse(file_path)
    except (ET.ParseError, OSError) as e:
        raise ValueError(f"Cannot parse evaluation file {file_path}: {e}") from e

    root = tree.getroot()
    evaluations = []

    for qa_pair in root.findall(".//qa_pair"):
        question_elem = qa_pair.find("question")
        answer_elem = qa_pair.find("answer")

        if question_elem is not None and answer_elem is not None:
            evaluations.append({
                "question": (question_elem.text or "").strip(),
                "answer": (answer_elem.text or "").strip(),
            })

    return evaluations


def extract_xml_content(text: str, tag: str) -> str | None:
    """Extract content from XML tags."""
    pattern = rf"<{tag}>(.*?)</{tag}>"
    matches = re.findall(pattern, text, re.DOTALL)
    return matches[-1].strip() if matches else None


def openai_tools(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The MCP server's tools as OpenAI-compatible function tools."""
    return [
        {
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool.get("description") or "",
                "parameters": tool.get("input_schema")
                or {"type": "object", "properties": {}},
            },
        }
        for tool in tools
    ]


def chat_completion(
    base_url: str,
    api_key: str,
    model: str,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
) -> dict[str, Any]:
    """One chat completion from an OpenAI-compatible endpoint."""
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "max_tokens": 4096,
    }
    # An empty tools array is rejected by OpenAI; leave the key out instead.
    if tools:
        payload["tools"] = tools
    request = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{base_url} answered {e.code}: {detail}") from e
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as e:
        raise RuntimeError(f"Request to {base_url} failed: {e}") from e


async def agent_loop(
    base_url: str,
    api_key: str,
    model: str,
    question: str,
    tools: list[dict[str, Any]],
    connection: Any,
) -> tuple[str | None, dict[str, Any]]:
    """Run the agent loop with MCP tools."""
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": EVALUATION_PROMPT},
        {"role": "user", "content": question},
    ]
    tool_metrics: dict[str, Any] = {}

    for _ in range(MAX_TURNS):
        response = await asyncio.to_thread(
            chat_completion, base_url, api_key, model, messages, tools
        )
        choices = response.get("choices") or []
        if not choices:
            raise RuntimeError(f"Response from {base_url} had no choices: {response}")
        message = choices[0].get("message") or {}
        tool_calls = message.get("tool_calls") or []
        # Echo only the fields every endpoint accepts; provider extras (refusal,
        # reasoning_content, ...) are rejected on the next call.
        assistant: dict[str, Any] = {"role": "assistant", "content": message.get("content")}
        if tool_calls:
            assistant["tool_calls"] = tool_calls
        messages.append(assistant)
        if not tool_calls:
            return message.get("content"), tool_metrics

        for call in tool_calls:
            function = call.get("function") or {}
            tool_name = function.get("name", "")
            raw_arguments = function.get("arguments")
            try:
                tool_input = (
                    raw_arguments
                    if isinstance(raw_arguments, dict)
                    else json.loads(raw_arguments or "{}")
                )
            except json.JSONDecodeError:
                tool_input = {}

            tool_start_ts = time.time()
            try:
                tool_result = await connection.call_tool(tool_name, tool_input)
                tool_response = (
                    json.dumps(tool_result, default=str)
                    if isinstance(tool_result, (dict, list))
                    else str(tool_result)
                )
            except Exception as e:
                tool_response = f"Error executing tool {tool_name}: {str(e)}\n"
                tool_response += traceback.format_exc()
            tool_duration = time.time() - tool_start_ts

            if tool_name not in tool_metrics:
                tool_metrics[tool_name] = {"count": 0, "durations": []}
            tool_metrics[tool_name]["count"] += 1
            tool_metrics[tool_name]["durations"].append(tool_duration)

            messages.append({
                "role": "tool",
                "tool_call_id": call.get("id", ""),
                "content": tool_response,
            })

    raise RuntimeError(f"Model did not finish the task within {MAX_TURNS} turns")


async def evaluate_single_task(
    base_url: str,
    api_key: str,
    model: str,
    qa_pair: dict[str, Any],
    tools: list[dict[str, Any]],
    connection: Any,
    task_index: int,
) -> dict[str, Any]:
    """Evaluate a single QA pair with the given tools."""
    start_time = time.time()

    print(f"Task {task_index + 1}: Running task with question: {qa_pair['question']}")
    response, tool_metrics = await agent_loop(
        base_url, api_key, model, qa_pair["question"], tools, connection
    )

    response_value = extract_xml_content(response or "", "response")
    summary = extract_xml_content(response or "", "summary")
    feedback = extract_xml_content(response or "", "feedback")

    duration_seconds = time.time() - start_time

    return {
        "question": qa_pair["question"],
        "expected": qa_pair["answer"],
        "actual": response_value,
        "score": int(response_value == qa_pair["answer"]) if response_value else 0,
        "total_duration": duration_seconds,
        "tool_calls": tool_metrics,
        "num_tool_calls": sum(len(metrics["durations"]) for metrics in tool_metrics.values()),
        "summary": summary,
        "feedback": feedback,
    }


REPORT_HEADER = """
# Evaluation Report

## Summary

- **Accuracy**: {correct}/{total} ({accuracy:.1f}%)
- **Average Task Duration**: {average_duration_s:.2f}s
- **Average Tool Calls per Task**: {average_tool_calls:.2f}
- **Total Tool Calls**: {total_tool_calls}

---
"""

TASK_TEMPLATE = """
### Task {task_num}

**Question**: {question}
**Ground Truth Answer**: `{expected_answer}`
**Actual Answer**: `{actual_answer}`
**Correct**: {correct_indicator}
**Duration**: {total_duration:.2f}s
**Tool Calls**: {tool_calls}

**Summary**
{summary}

**Feedback**
{feedback}

---
"""


async def run_evaluation(
    eval_path: Path,
    connection: Any,
    base_url: str,
    api_key: str,
    model: str,
    card: Path | None = None,
) -> str:
    """Run evaluation with MCP server tools."""
    print("🚀 Starting Evaluation")

    tools = await connection.list_tools()
    chat_tools = openai_tools(tools)
    print(f"📋 Loaded {len(tools)} tools from MCP server")

    qa_pairs = parse_evaluation_file(eval_path)
    if not qa_pairs:
        raise ValueError(f"No <qa_pair> entries with <question> and <answer> in {eval_path}")
    print(f"📋 Loaded {len(qa_pairs)} evaluation tasks")

    results = []
    for i, qa_pair in enumerate(qa_pairs):
        print(f"Processing task {i + 1}/{len(qa_pairs)}")
        try:
            result = await evaluate_single_task(
                base_url, api_key, model, qa_pair, chat_tools, connection, i
            )
        except Exception as e:
            # One failed task scores zero; the rest of the run still reports.
            print(f"Task {i + 1} failed: {e}")
            result = {
                "question": qa_pair["question"],
                "expected": qa_pair["answer"],
                "actual": None,
                "score": 0,
                "total_duration": 0.0,
                "tool_calls": {},
                "num_tool_calls": 0,
                "summary": None,
                "feedback": f"Task failed: {e}",
            }
        results.append(result)

    if card:
        write_evaluation_card(results, card)

    correct = sum(r["score"] for r in results)
    accuracy = (correct / len(results)) * 100 if results else 0
    average_duration_s = sum(r["total_duration"] for r in results) / len(results) if results else 0
    average_tool_calls = sum(r["num_tool_calls"] for r in results) / len(results) if results else 0
    total_tool_calls = sum(r["num_tool_calls"] for r in results)

    report = REPORT_HEADER.format(
        correct=correct,
        total=len(results),
        accuracy=accuracy,
        average_duration_s=average_duration_s,
        average_tool_calls=average_tool_calls,
        total_tool_calls=total_tool_calls,
    )

    report += "".join([
        TASK_TEMPLATE.format(
            task_num=i + 1,
            question=qa_pair["question"],
            expected_answer=qa_pair["answer"],
            actual_answer=result["actual"] or "N/A",
            correct_indicator="✅" if result["score"] else "❌",
            total_duration=result["total_duration"],
            tool_calls=json.dumps(result["tool_calls"], indent=2),
            summary=result["summary"] or "N/A",
            feedback=result["feedback"] or "N/A",
        )
        for i, (qa_pair, result) in enumerate(zip(qa_pairs, results))
    ])

    return report


def parse_headers(header_list: list[str]) -> dict[str, str]:
    """Parse header strings in format 'Key: Value' into a dictionary."""
    headers = {}
    if not header_list:
        return headers

    for header in header_list:
        if ":" in header:
            key, value = header.split(":", 1)
            headers[key.strip()] = value.strip()
        else:
            print(f"Warning: Ignoring malformed header: {header}")
    return headers


def parse_env_vars(env_list: list[str]) -> dict[str, str]:
    """Parse environment variable strings in format 'KEY=VALUE' into a dictionary."""
    env = {}
    if not env_list:
        return env

    for env_var in env_list:
        if "=" in env_var:
            key, value = env_var.split("=", 1)
            env[key.strip()] = value.strip()
        else:
            print(f"Warning: Ignoring malformed environment variable: {env_var}")
    return env


def api_config(args: argparse.Namespace) -> tuple[str, str, str]:
    """The endpoint, key and model from the flags or the environment."""
    base_url = (
        args.base_url
        or os.environ.get("EVAL_API_BASE")
        or os.environ.get("OPENAI_BASE_URL")
    )
    model = args.model or os.environ.get("EVAL_MODEL")
    api_key = os.environ.get(args.api_key_env) or os.environ.get("OPENAI_API_KEY")
    missing = [
        name
        for name, value in (
            ("--base-url, EVAL_API_BASE or OPENAI_BASE_URL", base_url),
            ("--model or EVAL_MODEL", model),
            (f"{args.api_key_env} or OPENAI_API_KEY", api_key),
        )
        if not value
    ]
    if missing:
        print(
            "Error: an OpenAI-compatible endpoint is required; set "
            + ", ".join(missing),
            file=sys.stderr,
        )
        sys.exit(2)
    return base_url, api_key, model


async def main():
    parser = argparse.ArgumentParser(
        description="Evaluate MCP servers using test questions",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Evaluate a local stdio MCP server
  python3 evaluation.py -t stdio -c python3 -a my_server.py eval.xml

  # Evaluate an SSE MCP server
  python3 evaluation.py -t sse -u https://example.com/mcp -H "Authorization: Bearer token" eval.xml

  # Evaluate an HTTP MCP server through an OpenAI-compatible endpoint
  EVAL_API_BASE=https://api.openai.com/v1 EVAL_API_KEY=... EVAL_MODEL=gpt-4o \\
    python3 evaluation.py -t http -u https://example.com/mcp eval.xml
        """,
    )

    parser.add_argument("eval_file", type=Path, help="Path to evaluation XML file")
    parser.add_argument("-t", "--transport", choices=["stdio", "sse", "http"], default="stdio", help="Transport type (default: stdio)")
    parser.add_argument("--base-url", help="OpenAI-compatible API base URL (default: $EVAL_API_BASE or $OPENAI_BASE_URL)")
    parser.add_argument("--api-key-env", default="EVAL_API_KEY", help="Environment variable holding the API key (fallback: $OPENAI_API_KEY)")
    parser.add_argument("-m", "--model", default=None, help="Model id (default: $EVAL_MODEL)")

    stdio_group = parser.add_argument_group("stdio options")
    stdio_group.add_argument("-c", "--command", help="Command to run MCP server (stdio only)")
    # append, not nargs="+": a greedy flag swallows the positional eval_file.
    stdio_group.add_argument("-a", "--args", action="append", metavar="ARG", help="Argument for the command; repeat for more (stdio only). Write -a=-y for an argument that starts with '-'")
    stdio_group.add_argument("-e", "--env", action="append", metavar="KEY=VALUE", help="Environment variable; repeat for more (stdio only)")

    remote_group = parser.add_argument_group("sse/http options")
    remote_group.add_argument("-u", "--url", help="MCP server URL (sse/http only)")
    remote_group.add_argument("-H", "--header", action="append", dest="headers", metavar="'Key: Value'", help="HTTP header; repeat for more (sse/http only)")

    parser.add_argument("-o", "--output", type=Path, help="Output file for evaluation report (default: stdout)")
    parser.add_argument("--card", type=Path, help="Also write the result as JSON for the skill's evaluation card")

    args = parser.parse_args()

    if not args.eval_file.exists():
        print(f"Error: Evaluation file not found: {args.eval_file}")
        sys.exit(1)

    base_url, api_key, model = api_config(args)
    headers = parse_headers(args.headers) if args.headers else None
    env_vars = parse_env_vars(args.env) if args.env else None

    try:
        connection = create_connection(
            transport=args.transport,
            command=args.command,
            args=args.args,
            env=env_vars,
            url=args.url,
            headers=headers,
        )
    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)

    print(f"🔗 Connecting to MCP server via {args.transport}...")

    try:
        async with connection:
            print("✅ Connected successfully")
            report = await run_evaluation(
                args.eval_file, connection, base_url, api_key, model, args.card
            )
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if args.output:
        args.output.write_text(report, encoding="utf-8")
        print(f"\n✅ Report saved to {args.output}")
    else:
        print("\n" + report)


if __name__ == "__main__":
    asyncio.run(main())
