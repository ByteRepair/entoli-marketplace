# MCP Builder

Guide for creating high-quality MCP (Model Context Protocol) servers that
enable LLMs to interact with external services through well-designed tools.
Use when building MCP servers to integrate external APIs or services, whether
in Python (FastMCP) or Node/TypeScript (MCP SDK).

Includes an Entoli card, skill `mcp-builder` card `evaluation`
(`ui/evaluation.xml`, previewed by `metadata.cards.evaluation`), that shows an
evaluation run's score and misses when the model calls `show_card`; see
`cards.md`. The evaluation script needs the `mcp` package and an
OpenAI-compatible endpoint (`EVAL_API_BASE`, `EVAL_API_KEY`, `EVAL_MODEL`).

Ported from `anthropics/skills` (`skills/mcp-builder`, commit `719bc4d`) and
modified for Entoli. The upstream licence travels with it in `LICENSE.txt`
(Apache License 2.0).
