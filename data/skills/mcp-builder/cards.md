# Showing an Evaluation as a Card

Run the evaluation with `scripts/evaluation.py`, adding `--card evaluation_card.json`:

```bash
python3 scripts/evaluation.py -t stdio -c python3 -a my_server.py --card evaluation_card.json evaluation.xml
```

The script talks to an OpenAI-compatible endpoint: set `EVAL_API_BASE`, `EVAL_API_KEY` and `EVAL_MODEL` (or pass `--base-url`, `--api-key-env` and `--model`).

Then call `show_card` with skill `mcp-builder`, card `evaluation` and `file` set to that JSON, so the user sees the score and which questions missed. Don't repeat the score in your reply; say what the misses suggest about the tools.
