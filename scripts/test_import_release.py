"""The release import's frontmatter edit: the marketplace's fields in metadata."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import import_release
import validate

FIELDS = {"author": "Entoli", "version": "1.0.2", "tags": "internal"}


def marked(text: str) -> str:
    return import_release.SkillMd(text, "demo").with_metadata(FIELDS)


class WithMetadata(unittest.TestCase):
    def test_adds_a_block_where_there_is_none(self):
        out = marked("---\nname: demo\ndescription: Does it.\n---\n\n# Demo\n")
        _, metadata, _ = validate.parse_frontmatter(out)
        self.assertEqual(metadata, FIELDS)
        self.assertTrue(out.endswith("---\n\n# Demo\n"))

    def test_keeps_what_the_release_put_in_metadata(self):
        out = marked(
            "---\nname: demo\ndescription: Does it.\nmetadata:\n"
            '  cards:\n    theme: \'{"name": "Arctic"}\'\n---\n'
        )
        _, metadata, _ = validate.parse_frontmatter(out)
        self.assertEqual(metadata, FIELDS)
        self.assertIn('  cards:\n    theme: \'{"name": "Arctic"}\'', out)

    def test_follows_the_block_s_own_indent(self):
        out = marked("---\nname: demo\nmetadata:\n    license: MIT\n---\n")
        self.assertIn("metadata:\n    author: Entoli\n", out)

    def test_refuses_a_field_the_release_already_sets(self):
        with self.assertRaisesRegex(SystemExit, "already sets version"):
            marked("---\nname: demo\nmetadata:\n  version: 9.9.9\n---\n")

    def test_takes_a_header_comment_for_a_block(self):
        out = marked("---\nname: demo\nmetadata:  # client keys\n  license: MIT\n---\n")
        _, metadata, _ = validate.parse_frontmatter(out)
        self.assertEqual(metadata, {**FIELDS, "license": "MIT"})

    def test_reads_crlf_and_a_byte_order_mark(self):
        out = marked("\ufeff---\r\nname: demo\r\n---\r\n")
        _, metadata, _ = validate.parse_frontmatter(out)
        self.assertEqual(metadata, FIELDS)

    def test_refuses_metadata_that_is_not_a_block(self):
        with self.assertRaisesRegex(SystemExit, "not a block"):
            marked("---\nname: demo\nmetadata: {}\n---\n")

    def test_refuses_a_file_with_no_frontmatter(self):
        with self.assertRaisesRegex(SystemExit, "no frontmatter"):
            marked("# Demo\n")


class Stage(unittest.TestCase):
    def test_copies_the_skill_and_adds_a_readme(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as out:
            skill = Path(src) / "demo"
            (skill / "ui").mkdir(parents=True)
            (skill / "SKILL.md").write_text(
                "---\nname: demo\ndescription: Does it.\n---\n"
            )
            (skill / "ui" / "card.xml").write_text("<card/>")

            import_release.ReleasedSkill(skill).stage(
                Path(out), import_release.Release("v1.0.2")
            )

            staged = Path(out) / "demo"
            self.assertEqual((staged / "ui" / "card.xml").read_text(), "<card/>")
            _, metadata, _ = validate.parse_frontmatter(
                (staged / "SKILL.md").read_text()
            )
            self.assertEqual(metadata, FIELDS)
            self.assertEqual(
                (staged / "README.md").read_text(),
                "# demo\n\nDoes it.\n\nImported from the skills release v1.0.2.\n",
            )


if __name__ == "__main__":
    unittest.main()
