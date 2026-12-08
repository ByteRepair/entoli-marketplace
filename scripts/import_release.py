#!/usr/bin/env python3
"""Import a skills release of ByteRepair/skills into _release/.

The app's presets stopped bundling the fork's skills; the marketplace
serves them instead, generated at build time: build_site.py runs this as
its first step. A release tag is the pruned and reworded tree, so the
import copies each skill directory verbatim and adds only what a local
entry needs here: the marketplace's fields in `metadata:` (author `Entoli`,
the tag's version, tags `internal`), beside whatever metadata the release
carries, and a README.md. skill-creator is skipped: entoli's presets bundle
their own copy, and a marketplace entry for what the app already ships is a
shadow, not a source.

The stage is wiped and refetched every build and never committed; the
build validates it with everything else.
"""

import argparse
import re
import shutil
import sys
import tarfile
import tempfile
import textwrap
import urllib.request
from pathlib import Path
from typing import NoReturn

import validate

ROOT = Path(__file__).resolve().parent.parent
STAGED_ROOT = ROOT / "_release"
SOURCE_REPO = "ByteRepair/skills"
AUTHOR = "Entoli"

# The one skip: entoli still bundles this as a preset under the same name.
SKIP = {"skill-creator"}


def fail(problem: str) -> NoReturn:
    """Stop the build: a release this import cannot stage serves nothing."""
    raise SystemExit(f"import_release: {problem}")


class Release:
    """One release tag of the skills fork."""

    def __init__(self, tag: str):
        self.tag = tag

    @classmethod
    def latest(cls) -> "Release":
        # The human latest-release URL is a redirect to /tag/<name>; the tag
        # is read off where it lands. One request, no API, no rate limit.
        with urllib.request.urlopen(
            f"https://github.com/{SOURCE_REPO}/releases/latest"
        ) as response:
            landed = response.geturl()
        match = re.search(r"/releases/tag/(v[\d.]+)$", landed)
        if not match:
            fail(f"{landed} does not name a release tag")
        return cls(match.group(1))

    @property
    def fields(self) -> dict[str, str]:
        """What the marketplace adds to every skill's `metadata:`."""
        return {
            "author": AUTHOR,
            "version": self.tag.removeprefix("v"),
            "tags": "internal",
        }

    def stage(self, root: Path) -> int:
        """Replace [root] with this release's skills; how many were staged."""
        url = f"https://github.com/{SOURCE_REPO}/archive/refs/tags/{self.tag}.tar.gz"
        if root.exists():
            shutil.rmtree(root)
        with tempfile.TemporaryDirectory() as work:
            with (
                urllib.request.urlopen(url) as response,
                tarfile.open(fileobj=response, mode="r|gz") as archive,
            ):
                archive.extractall(work, filter="data")
            # The archive's one top directory is <repo>-<tag>.
            skills_root = next(Path(work).glob("*/skills"), None)
            if skills_root is None or not skills_root.is_dir():
                fail(f"{self.tag} has no skills/ directory")
            skills = [
                ReleasedSkill(directory)
                for directory in sorted(skills_root.iterdir())
                if directory.is_dir() and directory.name not in SKIP
            ]
            for skill in skills:
                skill.stage(root / "skills", self)
        return len(skills)


class SkillMd:
    """A SKILL.md, edited only in its frontmatter's `metadata:` block.

    The edit inserts lines rather than re-emitting parsed YAML, so the rest
    of the file (quoting, folded descriptions, a card's preview JSON) stays
    exactly as the release wrote it.
    """

    def __init__(self, text: str, slug: str):
        self.slug = slug
        text = text.removeprefix("﻿").replace("\r\n", "\n")
        _, self.metadata, has_block = validate.parse_frontmatter(text)
        if not has_block:
            fail(f"{slug}'s SKILL.md has no frontmatter")
        self.lines = text.split("\n")
        # The same close validate.parse_frontmatter found: the next --- line.
        self.close = next(
            i for i, line in enumerate(self.lines[1:], 1) if line.startswith("---")
        )

    def with_metadata(self, fields: dict[str, str]) -> str:
        """The file with [fields] added to its `metadata:`."""
        if taken := sorted(self.metadata.keys() & fields.keys()):
            fail(f"{self.slug}'s metadata already sets {', '.join(taken)}")
        start = self._metadata_line()
        if start is None:
            at, indent, added = self.close, 2, ["metadata:"]
        else:
            at, indent, added = start + 1, self._child_indent(start), []
        added += [f"{' ' * indent}{key}: {value}" for key, value in fields.items()]
        return "\n".join(self.lines[:at] + added + self.lines[at:])

    def _metadata_line(self) -> int | None:
        for i in range(1, self.close):
            if match := re.match(r"metadata:(.*)$", self.lines[i]):
                # Anything after the colon but a comment is an inline map.
                if match.group(1).split("#", 1)[0].strip():
                    fail(f"{self.slug}'s metadata: is not a block")
                return i
        return None

    def _child_indent(self, start: int) -> int:
        """How far the first key under `metadata:` is indented, else two."""
        for line in self.lines[start + 1 : self.close]:
            if line.strip():
                return len(line) - len(line.lstrip(" ")) or 2
        return 2


class ReleasedSkill:
    """A skill directory as the release ships it, and as this site serves it."""

    def __init__(self, directory: Path):
        self.directory = directory
        self.text = (directory / "SKILL.md").read_text("utf-8")

    @property
    def slug(self) -> str:
        return self.directory.name

    def stage(self, root: Path, release: Release) -> None:
        out = root / self.slug
        shutil.copytree(self.directory, out, ignore=shutil.ignore_patterns("SKILL.md"))
        skill_md = SkillMd(self.text, self.slug)
        (out / "SKILL.md").write_text(skill_md.with_metadata(release.fields), "utf-8")
        (out / "README.md").write_text(self._readme(release), "utf-8")

    def _readme(self, release: Release) -> str:
        scalars, _, _ = validate.parse_frontmatter(self.text)
        # Wrapped to the prose norm; folding a released description to one
        # paragraph also flattens its trailing blank lines.
        description = " ".join(scalars.get("description", "").split())
        return (
            f"# {self.slug}\n\n"
            + textwrap.fill(description, width=80)
            + f"\n\nImported from the skills release {release.tag}.\n"
        )


def stage_release(tag: str | None = None) -> int:
    """Fetch, stage, count; raises so a failed fetch serves nothing."""
    release = Release(tag) if tag else Release.latest()
    staged = release.stage(STAGED_ROOT)
    print(f"import_release: staged {staged} skills from {release.tag}")
    return staged


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--tag", help="a release tag (vX.Y.Z); default: latest")
    stage_release(parser.parse_args().tag)
    return 0


if __name__ == "__main__":
    sys.exit(main())
