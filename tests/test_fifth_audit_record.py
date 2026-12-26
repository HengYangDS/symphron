"""Regression tests for the fifth audit's record-core and delivery findings."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_state import Ledgers, at, reading, said, shown

from symphron.delivery import session_state
from symphron.record import (
    DestinationFault,
    LedgerFault,
    StateFault,
    destinations,
    rows,
    view,
)


class HeldValidation(unittest.TestCase):
    def test_a_held_file_with_a_non_list_shown_is_not_trusted(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            path = session_state.held_path(home, "a", "s")
            path.parent.mkdir(parents=True)
            path.write_text(
                json.dumps(
                    {
                        "record": "r",
                        "session": "s",
                        "items": {},
                        "waiting": [],
                        "shown": 5,
                        "unread": "ok",
                    }
                ),
                encoding="utf-8",
            )
            self.assertIsNone(session_state.held(home, "a", "s", "r"))


class SameSecondControlReply(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def test_a_control_reply_at_the_same_moment_blocks_a_typed_confirmation(self):
        question = "Keep the old name? [D-1 v1]"
        self.ledgers.add(words=[said("Keep the old name.", 0, "rec-w1")], readings=[reading()])
        self.ledgers.add(questions=[shown(question, 2, "rec-q1", entry="D-1", version=1)])
        self.ledgers.add(
            questions=[
                shown(
                    "我这样理解：Keep the old name. [D-1 v1]",
                    3,
                    "rec-r1",
                    kind="restatement",
                    entry="D-1",
                    version=1,
                )
            ]
        )
        self.ledgers.add(
            words=[
                said(
                    "不认可",
                    4,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                ),
                said("同意", 4, "rec-t1"),
            ]
        )
        self.assertEqual(self.ledgers.state()[("D-1", 1)].state, "awaiting answer")


class ReadingRowsAndRestatements(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def test_a_readings_row_that_is_not_a_reading_is_skipped(self):
        self.ledgers.add(readings=[reading()])
        row = {
            "kind": "note",
            "entry": "D-1",
            "version": 1,
            "text": "Keep the old name.",
            "sha256": "0" * 64,
            "written_at": at(1),
            "quotes": [],
        }
        with (self.ledgers.readings).open("a", encoding="utf-8") as out:
            out.write(json.dumps(row) + "\n")
        self.assertEqual(self.ledgers.state()[("D-1", 1)].state, "not restated")

    def test_a_restatement_with_only_one_marker_field_is_not_bound(self):
        self.ledgers.add(words=[said("Keep the old name.", 0, "rec-w1")], readings=[reading()])
        self.ledgers.add(
            questions=[
                shown(
                    "Keep the old name. [D-1 v1]",
                    2,
                    "rec-r1",
                    kind="restatement",
                    entry="D-1",
                )
            ]
        )
        self.assertIn(("D-1", 1), self.ledgers.state())

    def test_a_question_row_must_name_a_known_kind_and_text_fields(self):
        row = shown("q", 1, "rec-q1", control="")
        with self.assertRaises(StateFault):
            rows.check_row(row, "a row", rows.QUESTION_ROW, StateFault)
        bad = shown("q", 1, "rec-q2", kind="other")
        with self.assertRaises(StateFault):
            rows.check_row(bad, "a row", rows.QUESTION_ROW, StateFault)


class LedgerMetadata(unittest.TestCase):
    def test_a_head_with_negative_lines_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "words.jsonl"
            path.write_text("", encoding="utf-8")
            path.with_name(path.name + ".head").write_text(
                json.dumps({"lines": -1, "last": ""}), encoding="utf-8"
            )
            from symphron.record import entries

            with self.assertRaises(LedgerFault):
                list(entries(path))


class BodyAndDestinations(unittest.TestCase):
    def test_an_absolute_plan_path_is_a_defect(self):
        text = "### T-1 · task · active\n\n- Words: 「w」.\n- Plan: /tmp/x.md\n"
        item = view.parse_body(text)[0]
        with tempfile.TemporaryDirectory() as folder:
            body = Path(folder) / "b.md"
            found = view.body_defects([item], body)
        self.assertTrue(any("names no .md file" in line for line in found))

    def test_an_own_word_row_without_its_identity_is_a_destination_fault(self):
        with tempfile.TemporaryDirectory() as folder:
            ledgers = Ledgers(folder)
            with self.assertRaises(DestinationFault):
                destinations.undestined(
                    ledgers,
                    words=[
                        {
                            "kind": "words",
                            "message_id": "m-1",
                            "text": "x",
                            "source": "own",
                            "agent": "a",
                            "session": "s",
                            "timestamp": at(1),
                        }
                    ],
                )

    def test_forget_truncates_a_held_file_it_cannot_unlink(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            path = session_state.held_path(home, "a", "s")
            path.parent.mkdir(parents=True)
            path.write_text("kept", encoding="utf-8")
            with mock.patch.object(Path, "unlink", side_effect=OSError("read only")):
                session_state.forget(home, "a", "s")
            self.assertEqual(path.read_text(encoding="utf-8"), "")


if __name__ == "__main__":
    unittest.main()
