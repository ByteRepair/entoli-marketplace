# Slack GIF Creator

Knowledge and utilities for creating animated GIFs optimized for Slack.
Provides constraints, validation tools, and animation concepts. Use when
users request animated GIFs for Slack like "make me a GIF of X doing Y for
Slack."

Includes an Entoli card, skill `slack-gif-creator` card `slack-check`
(`ui/slack-check.xml`, previewed by `metadata.cards.slack-check`), that shows
the GIF's Slack checks when the model calls `show_card`; see `cards.md`.

Ported from `anthropics/skills` (`skills/slack-gif-creator`, commit `719bc4d`)
and modified for Entoli. The upstream licence travels with it in `LICENSE.txt`
(Apache License 2.0).
