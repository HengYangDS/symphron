"""The convention for agents, generated from the conventions data: every phrase, marker form and
answer list the product matches is in the text, and a changed value changes the text."""

import copy
import io
import os
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from symphron.cli import main
from symphron.extraction import conventions
from symphron.install import convention_text


class ConventionText(unittest.TestCase):
    def setUp(self):
        self.rules = conventions()
        self.text = convention_text()

    def test_the_text_names_every_restatement_phrase(self):
        for phrase in self.rules["restatement_phrases"]:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.text)

    def test_the_text_names_every_answer_the_conventions_hold(self):
        agreement = self.rules["agreement"]
        for name in ("confirm_answers", "reject_answers", "no_change_answers", "approve_answers"):
            for word in agreement[name]:
                with self.subTest(name=name, word=word):
                    self.assertIn(word, self.text)

    def test_each_marker_form_matches_the_pattern_it_stands_for(self):
        for form, pattern in (("question_form", "marker"), ("approval_form", "approval_marker")):
            with self.subTest(form=form):
                written = self.rules[form].replace("<ID>", "C-1").replace("<N>", "1")
                self.assertIsNotNone(re.fullmatch(self.rules[pattern], written))
                self.assertIn(self.rules[form], self.text)

    def test_the_text_limits_the_answer_lists_to_the_question_control(self):
        text = convention_text()
        self.assertIn("a next message that is one of the confirming phrases", text)
        self.assertIn("In the question control, confirm:", text)
        self.assertIn(
            "A typed rejecting phrase right after one restatement leaves the reading awaiting an"
            " answer.",
            text,
        )

    def test_the_text_has_no_unfilled_placeholder(self):
        self.assertIsNone(re.search(r"\{[a-z_]+\}", self.text))

    def test_the_body_labels_in_the_text_follow_the_body_grammar(self):
        changed = copy.deepcopy(self.rules)
        changed["body"]["words_label"] = "Verbatim"
        changed["body"]["reading_label"] = "Interpretation"
        text = convention_text(changed)
        self.assertIn("in Verbatim and your reading in Interpretation", text)
        self.assertNotIn("in Words and your reading in Reading", text)

    def test_a_changed_conventions_value_changes_the_text(self):
        changed = copy.deepcopy(self.rules)
        changed["restatement_phrases"] = ["Read as"]
        changed["agreement"]["confirm_answers"] = ["Sure"]
        changed["question_form"] = "[item <ID> version <N>]"
        text = convention_text(changed)
        self.assertIn("Read as", text)
        self.assertIn("Sure", text)
        self.assertIn("[item <ID> version <N>]", text)
        self.assertNotIn("I read this as", text)
        self.assertNotIn("认可这一版", text)


class ConventionCommand(unittest.TestCase):
    def test_the_command_prints_the_generated_convention_and_changes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder) / "home"
            home.mkdir()
            (home / "config.toml").write_text("", encoding="utf-8")
            before = sorted(path.name for path in home.iterdir())
            out = io.StringIO()
            with (
                mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(home)}),
                redirect_stdout(out),
            ):
                code = main(["convention"])
            self.assertEqual(code, 0)
            self.assertEqual(out.getvalue(), convention_text())
            self.assertEqual(sorted(path.name for path in home.iterdir()), before)
            self.assertEqual((home / "config.toml").read_text(encoding="utf-8"), "")


if __name__ == "__main__":
    unittest.main()
