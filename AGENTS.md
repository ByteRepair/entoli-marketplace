# AGENTS.md

Guidance for AI coding agents working in this repository. The schema lives
in [README.md](README.md) and is enforced by `scripts/validate.py` — read
both before touching content.

## What this repo is

Marketplace content for entoli: skills and agents under `data/`, published
to GitHub Pages on merge to `main`. Content is the product; `scripts/` and
`.github/` exist to validate and publish it.

Skills follow the [Agent Skills spec](https://agentskills.io/specification) —
entoli implements that spec, and this repo must too: spec-conformant
`SKILL.md` frontmatter (real YAML: block scalars, comments, quoting all fine),
`name` matching the directory, and nothing outside the spec's key set at the
top level. Agents are an entoli content type modeled on the same convention.

Skills ported from another repository live here like any other local entry:
they keep their upstream licence in the entry directory, name its licence in
`license:`, and state the source and commit in their `README.md`. They are
tagged `internal` — Entoli's own ports of upstream skills, not third-party
submissions.

## Commands

- Validate everything: `python3 scripts/validate.py`
- Check the collections: `python3 scripts/collection_files.py`
- Validate one entry: `python3 scripts/validate.py --entry data/skills/<slug>`
- Validate with entoli's own rules (source of truth; needs a sibling
  `../entoli` checkout with `flutter pub get` run once):
  `dart run ../entoli/tool/validate_marketplace.dart`
- Both validators over the fixture set (the tier-sync guarantee):
  `ENTOLI_CHECKOUT=../entoli dart tool/frontmatter_diff_test.dart`
- Build the site into `_site/`: `python3 scripts/build_site.py`
- Preview (then open [localhost:8621](http://localhost:8621)):
  `python3 -m http.server 8621 --directory _site`
- Lint Python: `ruff check scripts && ruff format scripts`
- Lint changed markdown: `markdownlint <files>`

## Layout reminder

- `data/<kind>/<slug>/` are local entries: `SKILL.md` (skills) or `PROMPT.md`
  (agents) with frontmatter, plus `README.md`. Frontmatter-only metadata;
  there is no index file.
- `ext/<kind>/<slug>/` are remote entries: a single `index.toml` manifest
  (keys `repo`, `ref`, `path`, `tags`, `name`, `summary`) pointing at content in another GitHub
  repository — nothing else sits in the directory. See README "Remote
  entries".
- `collections/<kind>.toml` groups entries the app shows together, by
  index key; an ext manifest with sub-entries is a collection already. An
  entry added to a section belongs in a collection unless it is one of a
  kind. See README "Collections".

## Skills or agents

README "Skills or agents" is the policy for which to write and the
required shape of each; follow it.

## Rules

- Entries are frontmatter-only; there is no index file. Marketplace
  metadata rides under `metadata:`: `author` (required), `version`
  (SemVer), `tags` (comma-separated plain string, not a YAML list).
- Skill `SKILL.md`: `name` must equal the directory slug, top-level keys
  are limited to the Agent Skills spec set.
- Agent `PROMPT.md`: only `description` and `metadata` at the top level;
  never a `name` key — an agent's name is its file name.
- Ext manifests declare location (`repo`, `ref`, `path`, `tags`) and
  optionally the collection's `name` and `summary`: no entry metadata, since
  `version` etc. come from the fetched entry's own frontmatter so nothing goes
  stale against its source. `tags` are optional marketplace-side extras
  appended to the source's tags.
- CI runs entoli's Dart CLI (`entoli/tool/validate_marketplace.dart`) as
  the validation source of truth, and `tool/frontmatter_diff_test.dart`
  over the same fixtures with `scripts/validate.py`, the Python mirror of
  the same rules for local use without a Dart toolchain. If entoli's
  `lib/domain/frontmatter.dart` or
  `lib/data/prompts/skill_validate.dart` change upstream, re-mirror them
  in `validate.py` and run the fixture test (command above) — both tiers
  must agree.
- ext/ is validated only by the Python tier (`scripts/validate.py` +
  `scripts/fetch_remote.py`): it fetches the remote content over the GitHub
  API and applies the same frontmatter rules (with the contributor-author
  exception documented in README). CI green means both entoli accepts the
  local entries and the remote content passes the same rules.
- The Python mirror imports PyYAML (system-installed locally and on CI
  runners, no install step); the Dart CLI is the only tier allowed to be
  stricter than what entoli's own parsers enforce — never the Python one.
- `_site/` is generated output; never commit it.
- CI green must mean entoli accepts the entry.
