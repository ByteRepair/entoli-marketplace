#!/usr/bin/env python3
"""Import the latest skills release of ByteRepair/skills into _release/.

The app's presets stopped bundling the fork's skills; the marketplace
serves them instead, generated at build time: build_site.py runs this as
its first step. A release tag is the pruned and reworded tree, so the
import copies each skill directory verbatim and adds only what a local
entry needs here: the marketplace's fields in `metadata:` (author `Entoli`,
the tag's version, tags `internal`) and a README.md. skill-creator is
skipped: entoli's presets bundle their own copy, and a marketplace entry
for what the app already ships is a shadow, not a source.

The stage is wiped and refetched every build and never committed; the
build validates it with everything else.
"""

import re
import shutil
import sys
import tarfile
import tempfile
import textwrap
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import validate

ROOT = Path(__file__).resolve().parent.parent
STAGED_ROOT = ROOT / "_release"
SOURCE_REPO = "ByteRepair/skills"
AUTHOR = "Entoli"

# The one skip: entoli still bundles this as a preset under the same name.
SKIP = {"skill-creator"}


class ReleaseRejected(SystemExit):
    """A release this import cannot stage; the build serves nothing."""

    def __init__(self, problem: str):
        super().__init__(f"import_release: {problem}")


class Release:
    """One release tag of the skills fork, and the skill directories it ships."""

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
            raise ReleaseRejected(f"{landed} does not name a release tag")
        return cls(match.group(1))

    @property
    def version(self) -> str:
        return self.tag.removeprefix("v")

    @contextmanager
    def skills(self) -> Iterator[list["ReleasedSkill"]]:
        """The release's skills, unpacked for as long as the block runs."""
        url = f"https://github.com/{SOURCE_REPO}/archive/refs/tags/{self.tag}.tar.gz"
        with tempfile.TemporaryDirectory() as work:
            archive, _ = urllib.request.urlretrieve(url)
            with tarfile.open(archive, "r:gz") as unpacked:
                unpacked.extractall(work, filter="data")
            # The archive root is <repo>-<tag>; looking for skills/ under it
            # keeps the import free of the tarball's naming.
            root = next(
                top / "skills"
                for top in Path(work).iterdir()
                if (top / "skills").is_dir()
            )
            yield [
                ReleasedSkill(directory)
                for directory in sorted(root.iterdir())
                if directory.is_dir() and directory.name not in SKIP
            ]


class SkillMd:
    """A SKILL.md, edited only in its frontmatter's `metadata:` block."""

    def __init__(self, text: str, slug: str):
        self.slug = slug
        self.lines = text.split("\n")
        self.close = next(
            (i for i, line in enumerate(self.lines[1:], 1) if line == "---"), None
        )
        if self.lines[0] != "---" or self.close is None:
            raise ReleaseRejected(f"{slug}'s SKILL.md has no frontmatter")

    def with_metadata(self, fields: dict[str, str]) -> str:
        """The file with [fields] in its `metadata:`, kept beside whatever
        the release already put there (a card's preview data, say)."""
        start = self._metadata_line()
        if start is None:
            added = ["metadata:", *(f"  {k}: {v}" for k, v in fields.items())]
            return self._insert(self.close, added)
        if self.lines[start].removeprefix("metadata:").strip():
            raise ReleaseRejected(f"{self.slug}'s metadata: is not a block")
        indent, present = self._children(start)
        if taken := sorted(present & fields.keys()):
            raise ReleaseRejected(
                f"{self.slug}'s metadata already sets {', '.join(taken)}, "
                "which this import writes"
            )
        added = [f"{' ' * indent}{k}: {v}" for k, v in fields.items()]
        return self._insert(start + 1, added)

    def _metadata_line(self) -> int | None:
        return next(
            (
                i
                for i in range(1, self.close)
                if re.match(r"metadata:(\s|$)", self.lines[i])
            ),
            None,
        )

    def _children(self, start: int) -> tuple[int, set[str]]:
        """The indent of the keys directly under `metadata:`, and those keys."""
        indent, keys = None, set()
        for line in self.lines[start + 1 : self.close]:
            if not line.strip():
                continue
            depth = len(line) - len(line.lstrip(" "))
            if depth == 0:
                break
            indent = indent or depth
            if depth == indent and (key := re.match(r"([\w-]+):", line.lstrip())):
                keys.add(key.group(1))
        return indent or 2, keys

    def _insert(self, at: int, added: list[str]) -> str:
        return "\n".join(self.lines[:at] + added + self.lines[at:])


class ReleasedSkill:
    """A skill directory as the release ships it, and as this site serves it."""

    def __init__(self, directory: Path):
        self.directory = directory
        self.slug = directory.name
        self.skill_md = (directory / "SKILL.md").read_text("utf-8")

    def stage(self, root: Path, release: Release) -> None:
        out = root / "skills" / self.slug
        shutil.copytree(self.directory, out)
        (out / "SKILL.md").write_text(self._marked(release), "utf-8")
        (out / "README.md").write_text(self._readme(release), "utf-8")

    def _marked(self, release: Release) -> str:
        return SkillMd(self.skill_md, self.slug).with_metadata(
            {"author": AUTHOR, "version": release.version, "tags": "internal"}
        )

    def _readme(self, release: Release) -> str:
        scalars, _, _ = validate.parse_frontmatter(self.skill_md)
        # Wrapped to the prose norm; folding a released description to one
        # paragraph also flattens its trailing blank lines.
        description = " ".join(scalars.get("description", "").split())
        return (
            f"# {self.slug}\n\n"
            + textwrap.fill(description, width=80)
            + f"\n\nImported from the skills release {release.tag}.\n"
        )


def stage_release() -> int:
    """Fetch, stage, count; raises so a failed fetch serves nothing."""
    release = Release.latest()
    with release.skills() as skills:
        if STAGED_ROOT.exists():
            shutil.rmtree(STAGED_ROOT)
        for skill in skills:
            skill.stage(STAGED_ROOT, release)
    print(f"import_release: staged {len(skills)} skills from {release.tag}")
    return len(skills)


def main() -> int:
    stage_release()
    return 0


if __name__ == "__main__":
    sys.exit(main())
