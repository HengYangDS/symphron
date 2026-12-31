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


if __name__ == "__main__":
    unittest.main()
