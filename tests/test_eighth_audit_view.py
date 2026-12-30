"""Eighth audit: view and item fixes — fence closing, projection cut order, bold colon labels,
prompt `..` tokens, empty field labels, and `item show` on an unreadable readings ledger."""

import tempfile
import unittest
from pathlib import Path

from test_state import at

from symphron.record import BodyFault, Ledgers, adopt, item_write, project, view

BODY = """### G-1 · goal · active

- Words: 「keep my words in front of the agent」.
- Reading: keep the words in front of the agent.

### T-1 · task · active

- Words: 「finish the thing」.
- Reading: the thing is finished.
- Relations: serves G-1
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        (self.root / ".git").mkdir()
        self.ledgers = Ledgers(self.root / "records" / "invented")
        self.body = self.root / "record.md"

    def write(self, text=BODY):
        self.body.write_text(text, encoding="utf-8")
        adopt(self.ledgers, self.body, at(0))


class Fences(Base):
    def test_an_info_string_does_not_close_a_fence(self):
        text = (
            "### G-1 · goal · active\n\n- Words: 「w」.\n\n"
            "```\n```markdown\n### T-9 · note · active\n\n- Words: 「example」.\n```\n"
        )
        self.assertEqual([item.id for item in view.parse_body(text)], ["G-1"])

    def test_a_four_space_indented_fence_line_does_not_close_a_fence(self):
        text = (
            "### G-1 · goal · active\n\n- Words: 「w」.\n\n"
            "```\n    ```\n### T-9 · note · active\n\n- Words: 「example」.\n```\n"
        )
        self.assertEqual([item.id for item in view.parse_body(text)], ["G-1"])


class BoldLabel(Base):
    def test_a_bold_label_with_a_colon_is_refused(self):
        with self.assertRaises(BodyFault):
            view.parse_body("### T-1 · task · active\n\n- **Foo: bar** — x\n")

    def test_a_plain_colon_label_still_reads(self):
        parsed = view.parse_body("### T-1 · task · active\n\n- Carrier: notes.md\n")
        self.assertEqual(parsed[0].fields, {"Carrier": "notes.md"})


class EmptyLabels(unittest.TestCase):
    def test_an_empty_colon_label_is_refused(self):
        with self.assertRaises(BodyFault):
            view.parse_body("### T-1 · task · active\n\n-   : x\n")

    def test_a_header_only_colon_line_is_refused(self):
        with self.assertRaises(BodyFault):
            view.parse_body("### T-1 · task · active\n\n- : x\n")

    def test_a_bold_label_that_cuts_to_nothing_is_refused(self):
        with self.assertRaises(BodyFault):
            view.parse_body("### T-1 · task · active\n\n- **（note）** — x\n")


class PromptPaths(unittest.TestCase):
    def test_a_token_ending_in_two_dots_is_not_stripped_to_a_relative_directory(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(root, ignore_errors=True))
        self.assertEqual(view._prompt_paths("see ./..", root), [])


class CutOrder(Base):
    def test_the_boundary_budget_cuts_one_item_not_two(self):
        self.write()
        full = len(project(self.body, self.ledgers, budget=10**6).text)
        found = None
        for budget in range(full, 0, -1):
            shown = project(self.body, self.ledgers, budget=budget)
            if shown.cut:
                found = shown
                break
        self.assertIsNotNone(found)
        self.assertEqual(found.cut, 1)
        self.assertEqual(found.shown, frozenset({"T-1"}))


class ShowUnreadable(Base):
    def test_an_unreadable_readings_ledger_still_prints_the_item(self):
        self.write()
        readings = self.ledgers.readings
        if readings.is_file():
            readings.unlink()
        readings.mkdir()
        text = item_write.show_item(self.ledgers, self.body, "T-1")
        self.assertIn("T-1", text)
        self.assertIn("How it stands cannot be told", text)
