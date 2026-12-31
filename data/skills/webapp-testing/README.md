# Web Application Testing

Toolkit for interacting with and testing local web applications using
Playwright. Supports verifying frontend functionality, debugging UI behavior,
capturing browser screenshots, and viewing browser logs.

The scripts need Python 3 with Playwright; without it, use Entoli's `browser`
skill tools instead, which drive a real browser on the user's machine.

Includes an Entoli card, skill `webapp-testing` card `test-run`
(`ui/test-run.xml`, previewed by `metadata.cards.test-run`), that shows each
check passing or failing when the model calls `show_card`; see `cards.md`.

Ported from `anthropics/skills` (`skills/webapp-testing`, commit `719bc4d`)
and modified for Entoli. The upstream licence travels with it in `LICENSE.txt`
(Apache License 2.0).
