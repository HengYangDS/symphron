"""Eleventh audit: record view fixes — prompt paths wrapped in marks or punctuation, and field
continuation stopped by list starts."""

import tempfile
import unittest
from pathlib import Path

from symphron.record import paths, view


class PromptPathsAround(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name).resolve()
        (self.root / "src").mkdir()
        (self.root / "docs").mkdir()

    def test_a_prompt_path_wrapped_in_marks_or_punctuation_is_read(self):
        for prompt in (
            "看`src/app.py`里的",
            "看**src/app.py**",
            "见（src/app.py）",
            "见(src/app.py)",
            "看「src/app.py」",
            "修改。src/app.py",
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual(view._prompt_paths(prompt, self.root), [self.root / "src/app.py"])

    def test_two_adjacent_markdown_links_both_name_their_paths(self):
        self.assertEqual(
            view._prompt_paths("[x](src/a.py)[y](docs/b.md)", self.root),
            [self.root / "src/a.py", self.root / "docs/b.md"],
        )

    def test_a_markdown_link_target_holding_parentheses_is_kept_whole(self):
        self.assertEqual(
            view._prompt_paths("[x](src/app/(main)/page.tsx)", self.root),
            [self.root / "src/app/(main)/page.tsx"],
        )

    def test_a_path_holding_parentheses_is_kept_whole(self):
        self.assertEqual(
            view._prompt_paths("see src/app/(main)/page.tsx", self.root),
            [self.root / "src/app/(main)/page.tsx"],
        )

    def test_a_markdown_link_target_holding_an_escaped_parenthesis_is_kept_whole(self):
        self.assertEqual(
            view._prompt_paths(r"[x](src/a\)b.py)", self.root),
            [self.root / "src/a)b.py"],
        )

    def test_a_markdown_link_target_in_angle_brackets_is_the_text_inside(self):
        self.assertEqual(paths._link_target("[x](<src/a(b.tsx>)", 4), "src/a(b.tsx")

    def test_an_unclosed_markdown_link_target_is_unescaped(self):
        self.assertEqual(paths._link_target(r"[x](src/a\)", 4), "src/a)")

    def test_an_angle_bracket_link_target_ends_at_an_unescaped_gt(self):
        self.assertEqual(paths._link_target(r"[x](<a\>b.py>)", 4), r"a\>b.py")


class ContinuationListStarts(unittest.TestCase):
    def test_a_field_does_not_continue_into_a_list_start(self):
        for line in ("* note", "+ note", "1. note", "10) note"):
            with self.subTest(line=line):
                text = f"### T-1 · task · active\n\n- Words: 「w」.\n{line}\n- Carrier: x\n"
                item = view.parse_body(text)[0]
                self.assertEqual(item.fields["Words"], "「w」.")
                self.assertEqual(item.fields["Carrier"], "x")
