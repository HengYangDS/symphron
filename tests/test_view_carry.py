"""Cases from the independent review of the projection after it was carried onto the released
base, 2026-12-08; on invented bodies and ledgers only."""

import tempfile
import unittest
from pathlib import Path

from test_state import Ledgers, at, said, shown

from symphron.record import append
from symphron.state import StateFault
from symphron.view import parse_body, project

BODY = """# Invented record

## Decisions

### D-1 · decision · active

- Words: 「先不换」 (Bitwarden stays).
- Reading: Bitwarden stays for now.

### T-1 · task · active

- Words: 「finish the thing」.
- Reading: the thing is finished this week.
"""


def corrected(ledgers, entry="D-1"):
    """A control answer that corrected version 1 of an entry."""
    question = f"Is this what you meant? [{entry} v1]"
    ledgers.add(
        questions=[shown(question, 2, "rec-q1", entry=entry, version=1, control="AskUserQuestion")],
        words=[
            said(
                "No, other",
                3,
                "rec-a1",
                source="control",
                control="AskUserQuestion",
                question=question,
            )
        ],
    )


class Carry(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.body = Path(self.folder.name) / "record.md"
        self.body.write_text(BODY, encoding="utf-8")
        self.ledgers.add(words=[said("先不换", 0, "rec-0"), said("finish the thing", 0, "rec-1")])

    def tearDown(self):
        self.folder.cleanup()

    def run_projection(self, budget=4000):
        return project(
            self.body,
            self.ledgers.words,
            self.ledgers.questions,
            self.ledgers.readings,
            budget=budget,
            now=at(1),
        )

    def test_an_item_with_no_words_and_a_corrected_reading_keeps_a_line(self):
        # the words carry no quote and the reading is corrected, so nothing else would show it
        self.body.write_text(
            "### D-1 · decision · active\n\n- Words: no quote here.\n- Reading: Bitwarden stays.\n",
            encoding="utf-8",
        )
        self.run_projection()
        corrected(self.ledgers)
        text = self.run_projection().text
        self.assertIn("D-1", text.split("## To confirm", 1)[1] + "## To confirm")

    def test_a_byte_order_mark_does_not_drop_the_first_item(self):
        self.body.write_bytes(b"\xef\xbb\xbf" + BODY.encode("utf-8"))
        self.assertEqual(
            [i.id for i in parse_body(self.body.read_bytes().decode("utf-8"))], ["D-1", "T-1"]
        )

    def test_a_heading_indented_up_to_three_spaces_is_an_item(self):
        items = parse_body(BODY.replace("### T-1", "   ### T-1"))
        self.assertEqual([i.id for i in items], ["D-1", "T-1"])

    def test_a_heading_inside_a_fenced_block_is_not_an_item(self):
        fenced = BODY + "\n```\n### X-9 · task · active\n\n- Words: 「not an item」.\n```\n"
        self.assertEqual([i.id for i in parse_body(fenced)], ["D-1", "T-1"])

    def test_a_field_continued_on_indented_lines_keeps_its_whole_text(self):
        items = parse_body(
            BODY.replace(
                "「先不换」 (Bitwarden stays).", "「先不换」 and\n  「先不换」 (Bitwarden stays)."
            )
        )
        self.assertEqual(items[0].quotes, ["先不换", "先不换"])

    def test_a_shortened_item_counts_only_when_a_reading_line_was_dropped(self):
        # D-1's reading is corrected, so it has no reading line to shorten; T-1's does
        self.run_projection()
        corrected(self.ledgers, "D-1")
        full = self.run_projection()
        result = self.run_projection(budget=len(full.text) - 1)
        self.assertEqual(result.shortened, 1)
        self.assertIn("1 shortened", result.text.splitlines()[0])

    def test_an_item_shortened_and_then_cut_is_counted_as_cut_only(self):
        self.run_projection()
        corrected(self.ledgers, "D-1")
        full = self.run_projection()
        result = self.run_projection(budget=len(full.text) - len(full.text.splitlines()[-1]) - 30)
        self.assertEqual(result.shortened, 0)
        self.assertEqual(result.cut, 1)

    def test_a_malformed_words_entry_stops_with_a_state_fault(self):
        # a whole line the chain accepts, whose entry lacks the record it was said in
        append(self.ledgers.words, [{"kind": "words", "source": "own", "text": "x"}])
        with self.assertRaises(StateFault):
            self.run_projection()

    def test_cut_order_follows_the_keep_order(self):
        body = (
            "### G-1 · goal · active\n\n- Words: 「a goal」.\n"
            "### C-1 · constraint · active\n\n- Words: 「a constraint」.\n"
            "### T-1 · task · active\n\n- Words: 「a task」.\n"
        )
        self.body.write_text(body, encoding="utf-8")
        self.ledgers.add(
            words=[
                said("a goal", 0, "r-1"),
                said("a constraint", 0, "r-2"),
                said("a task", 0, "r-3"),
            ]
        )
        full = self.run_projection()
        task = [line for line in full.text.splitlines() if "a task" in line][0]
        result = self.run_projection(budget=len(full.text) - len(task) - 2)
        self.assertEqual(result.cut, 1)
        self.assertIn("a goal", result.text)
        self.assertIn("a constraint", result.text)
        self.assertNotIn("a task", result.text.split("\n", 1)[1])

    def test_a_never_cut_item_with_a_reading_is_shortened_not_cut(self):
        result = self.run_projection(budget=200)
        self.assertIn("D-1", result.text)
        self.assertGreaterEqual(result.shortened, 1)

    def test_a_relation_names_an_identifier_of_several_letters(self):
        items = parse_body(
            BODY.replace("- Reading: the thing", "- Relations: serves AB-12.\n- Reading: the thing")
        )
        self.assertEqual(items[1].serves, ["AB-12"])
