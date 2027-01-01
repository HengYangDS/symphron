"""Ninth audit: view fixes — an item heading without a space after `###` stops the read, an
abbreviation's period does not cut a one-sentence reading, and an ellipsis is dropped from a
prompt path."""

import tempfile
import unittest
from pathlib import Path

from symphron.record import BodyFault, view


class HeadingWithoutSpace(unittest.TestCase):
    def test_a_body_starting_with_such_a_heading_stops_with_a_line_error(self):
        with self.assertRaises(BodyFault):
            view.parse_body("###D-1 · decision · active\n\n- Words: 「the words」\n")

    def test_such_a_heading_after_a_field_does_not_join_the_previous_item(self):
        text = (
            "### D-1 · decision · active\n\n- Words: 「a」\n"
            "###D-2 · decision · active\n\n- Reading: x\n"
        )
        with self.assertRaises(BodyFault):
            view.parse_body(text)


class AbbreviationInReading(unittest.TestCase):
    def test_a_period_of_an_abbreviation_does_not_cut_a_one_sentence_reading(self):
        reading = "Use the flag, e.g. --everywhere, to widen."
        self.assertEqual(view._sentence(reading, 110), reading)

    def test_a_new_sentence_after_a_period_still_cuts(self):
        self.assertEqual(view._sentence("First sentence. Second one.", 110), "First sentence. […]")


class PromptEllipsis(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name).resolve()
        (self.root / "src").mkdir()

    def test_a_trailing_ellipsis_is_dropped_from_a_path(self):
        for token in ("src/app.py…", "src/app.py...", "`src/app.py…`"):
            with self.subTest(token=token):
                paths = view._prompt_paths(f"see {token}", self.root)
                self.assertEqual(paths, [self.root / "src" / "app.py"])

    def test_a_parent_directory_token_is_still_kept_out(self):
        self.assertEqual(view._prompt_paths("see ../..", self.root), [])
        self.assertEqual(view._prompt_paths("see src/..", self.root), [self.root])

    def test_a_directory_followed_by_an_ellipsis_names_the_directory(self):
        self.assertEqual(view._prompt_paths("see src/...", self.root), [self.root / "src"])


class IndentedBoldGrammarField(unittest.TestCase):
    def test_an_indented_bold_grammar_field_stops_the_read(self):
        for line in ("  - **Words:** 「b」", "  - **Reading:** x"):
            with self.subTest(line=line):
                text = f"### D-1 · decision · active\n\n- Words: 「a」\n{line}\n"
                with self.assertRaises(BodyFault):
                    view.parse_body(text)


class TwoSpaceBoldField(unittest.TestCase):
    def test_a_bold_field_after_two_spaces_is_read(self):
        text = (
            "### D-1 · decision · active\n\n"
            "-  **Words** — 「my words」\n"
            "-  **Reading** — the plan\n"
        )
        (item,) = view.parse_body(text)
        self.assertEqual(item.fields["Words"], "「my words」")
        self.assertEqual(item.fields["Reading"], "the plan")

    def test_a_bold_colon_field_after_two_spaces_is_refused(self):
        text = "### D-1 · decision · active\n\n-  **Words:** 「a」\n"
        with self.assertRaises(BodyFault):
            view.parse_body(text)


class PlanOnAnyLevel(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name).resolve()
        self.body = self.root / "record.md"

    def test_a_plan_on_a_level_that_does_not_require_one_is_checked(self):
        (self.root / "plan.md").write_text("T-1\n", encoding="utf-8")
        text = "### C-1 · constraint · active\n\n- Words: 「w」.\n- Plan: plan.md\n"
        found = view.body_defects(view.parse_body(text), self.body)
        self.assertTrue(any("does not name it" in line for line in found), found)

    def test_a_plan_file_that_does_not_exist_is_a_defect(self):
        text = "### D-1 · decision · active\n\n- Words: 「w」.\n- Plan: notes/gone.md\n"
        found = view.body_defects(view.parse_body(text), self.body)
        self.assertTrue(any("does not name it" in line for line in found), found)


class PromptBrackets(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name).resolve()

    def test_a_prompt_path_with_a_bracket_keeps_its_prefix(self):
        for prompt, rel in (
            ("fix src/app/[id]/page.tsx", "src/app/[id]/page.tsx"),
            ("see src/<name>/page.tsx", "src/<name>/page.tsx"),
            ("see [x](src/[id]/page.tsx)", "src/[id]/page.tsx"),
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual(view._prompt_paths(prompt, self.root), [self.root / rel])


class EnglishSentenceClosers(unittest.TestCase):
    def test_a_period_before_a_closing_quote_or_bracket_ends_the_sentence(self):
        self.assertEqual(view._sentence('Say "hi." Then more.', 110), 'Say "hi." […]')
        self.assertEqual(view._sentence("This is (done.) Next one.", 110), "This is (done.) […]")


class ExcerptQuotes(unittest.TestCase):
    def test_a_truncated_excerpt_keeps_its_quotes_balanced(self):
        text = view._excerpt(["a" * 56, "b" * 20], 60)
        self.assertEqual(text, "「" + "a" * 56 + "[…]」")
        self.assertEqual(text.count("「"), text.count("」"))

    def test_a_cut_on_a_separator_bracket_drops_both_brackets(self):
        text = view._excerpt(["a" * 55, "b" * 20], 60)
        self.assertEqual(text, "「" + "a" * 55 + "[…]」")
        self.assertEqual(text.count("「"), text.count("」"))


if __name__ == "__main__":
    unittest.main()
