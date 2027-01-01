"""Ninth audit: CLI and delivery fixes — `--json` before a value flag, and a directory switch
with a relation that applies only in one directory."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from test_hook_later_prompt import LaterPromptCase

from symphron.cli import main
from symphron.record import add, change, read


class JsonBeforeValueFlag(unittest.TestCase):
    def run_main(self, argv):
        home = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(home, ignore_errors=True))
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"SYMPHRON_HOME": home}):
            with redirect_stdout(out):
                code = main(argv)
        return code, out.getvalue()

    def test_json_before_a_reply_form_value_gives_a_json_document(self):
        missing = "/nonexistent/reply.md"
        for argv in (
            ["--json", "install", "--reply-form", missing],
            ["install", "--json", "--reply-form", missing],
        ):
            with self.subTest(argv=argv):
                code, out = self.run_main(argv)
                self.assertEqual(code, 1, out)
                document = json.loads(out)
                self.assertFalse(document["ok"])
                self.assertEqual(document["command"], "symphron install")

    def test_json_before_an_output_style_value_gives_a_json_document(self):
        code, out = self.run_main(
            ["--json", "install", "--output-style", "/nonexistent/style.md", "--check"]
        )
        self.assertNotEqual(code, 2, out)
        self.assertIn("state", json.loads(out))


class DirectorySwitch(LaterPromptCase):
    def setUp(self):
        super().setUp()
        self.src = str(self.body.parent / "src")
        (self.body.parent / "src").mkdir()
        self.edit(
            add,
            "G-1",
            level="goal",
            fields=[
                "Words=「goal words」",
                "Carrier=a",
                "Plan=none (no plan file)",
            ],
            applies=["src"],
        )
        read(
            self.ledgers,
            self.body,
            id="G-1",
            text="goal reading",
            by={"person": True},
            now=self.stamp(),
        )
        self.edit(
            add,
            "T-2",
            level="task",
            fields=[
                "Words=「task words」",
                "Carrier=a",
                "Plan=none (no plan file)",
                "Relations=serves G-1",
            ],
        )
        first = self.ask(cwd=self.src)
        self.assertIn("serves G-1", first)
        self.settle()
        self.assertIsNone(self.ask(cwd=self.src))

    def test_switching_directory_without_a_change_says_nothing(self):
        self.assertIsNone(self.ask())

    def test_returning_after_a_change_keeps_the_relation(self):
        self.assertIsNone(self.ask())
        self.edit(change, "T-2", fields=["Words=「new task words」"])
        news = self.ask(cwd=self.src)
        self.assertIn("new task words", news)
        self.assertIn("serves G-1", news)


class ChangedRelation(LaterPromptCase):
    def setUp(self):
        super().setUp()
        self.edit(
            add,
            "G-1",
            level="goal",
            fields=["Words=「goal words」", "Carrier=a", "Plan=none (no plan file)"],
            applies=["src"],
        )
        read(
            self.ledgers,
            self.body,
            id="G-1",
            text="goal reading",
            by={"person": True},
            now=self.stamp(),
        )
        self.edit(
            add,
            "T-2",
            level="task",
            fields=[
                "Words=「task words」",
                "Carrier=a",
                "Plan=none (no plan file)",
                "Relations=serves G-1",
            ],
        )
        first = self.ask()
        self.assertIn("T-2", first)
        self.assertNotIn("G-1", first)
        self.settle()

    def test_a_changed_item_names_a_goal_shown_in_the_same_changes_block(self):
        self.edit(change, "T-2", fields=["Words=「new task words」"])
        self.edit(change, "G-1", applies=[])
        news = self.ask()
        self.assertIn("G-1", news)
        self.assertIn("new task words", news)
        self.assertIn("serves G-1", news)


if __name__ == "__main__":
    unittest.main()
