# MCP Builder

Guide for creating high-quality MCP (Model Context Protocol) servers that
enable LLMs to interact with external services through well-designed tools.
Use when building MCP servers to integrate external APIs or services, whether
in Python (FastMCP) or Node/TypeScript (MCP SDK).

Includes an Entoli card (`ui/evaluation.xml`) that shows an evaluation run's
score and misses; see `cards.md`. The evaluation script calls the Anthropic
API (`ANTHROPIC_API_KEY`).

Ported from `anthropics/skills` (`skills/mcp-builder`, commit `719bc4d`) and
modified for Entoli. The upstream licence travels with it in `LICENSE.txt`
(Apache License 2.0).
