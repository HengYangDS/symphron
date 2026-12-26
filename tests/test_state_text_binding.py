"""Restatements without a marker bind by their text, computed from invented ledgers only."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from symphron.extraction import read_claude_code_questions
from symphron.record import Ledgers as RecordLedgers
from symphron.record import Reading, Unresolved, append, question_key, store_readings, word_key

AGENT, SESSION = "claude-code", "sess-invented"


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def at(minute):
    return f"2031-01-02T03:{minute:02d}:00.000Z"


def said(text, minute, record):
    return {
        "kind": "words",
        "agent": AGENT,
        "session": SESSION,
        "message_id": record,
        "timestamp": at(minute),
        "source": "own",
        "text": text,
        "sha256": sha(text),
        "evidence": "invented",
        "redacted": 0,
    }


def restated(text, minute, record, position=0, entry=None, version=None):
    row = {
        "kind": "restatement",
        "agent": AGENT,
        "session": SESSION,
        "message_id": record,
        "timestamp": at(minute),
        "position": position,
        "text": text,
        "sha256": sha(text),
    }
    return row | {k: v for k, v in (("entry", entry), ("version", version)) if v is not None}


def asked(text, minute, record, position=0):
    return restated(text, minute, record, position) | {"kind": "question"}


def reading(entry, version, text, minute):
    return Reading(entry=entry, version=version, text=text, written_at=at(minute))


class Ledgers(RecordLedgers):
    def __init__(self, folder):
        super().__init__(Path(folder))

    def add(self, words=(), questions=(), readings=()):
        if words:
            append(self.words, list(words), key=word_key)
        if questions:
            append(self.questions, list(questions), key=question_key)
        if readings:
            store_readings(self.readings, list(readings))

    def state(self):
        return self.agreement()


class TextBinding(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.ledgers.add(
            words=[said("Keep the old name.", 0, "rec-w1")],
            readings=[reading("D-1", 1, "Keep the old name.", 1)],
        )

    def tearDown(self):
        self.folder.cleanup()

    def state(self, key=("D-1", 1)):
        return self.ledgers.state()[key]

    def test_a_restatement_whose_text_is_the_latest_reading_binds(self):
        self.ledgers.add(questions=[restated("我这样理解：Keep the old name.", 2, "rec-a1")])
        states = self.ledgers.state()
        self.assertEqual(states[("D-1", 1)].state, "awaiting answer")
        self.assertEqual(states[("D-1", 1)].evidence["shown"], "rec-a1")
        self.assertEqual(states.unresolved, ())
        self.assertIsInstance(states, dict)

    def test_the_leading_phrase_and_colon_are_not_part_of_the_text(self):
        for text in (
            "I read this as: Keep the old name.",
            "I read this as Keep   the old name.",
            "我这样理解： Keep the old name.",
        ):
            with self.subTest(text=text):
                self.ledgers.questions.unlink(missing_ok=True)
                self.ledgers.questions.with_name("questions.jsonl.head").unlink(missing_ok=True)
                self.ledgers.add(questions=[restated(text, 2, "rec-a1")])
                self.assertEqual(self.state().state, "awaiting answer")

    def test_a_phrase_inside_the_reading_is_kept(self):
        self.ledgers.readings.unlink()
        self.ledgers.readings.with_name("readings.jsonl.head").unlink()
        self.ledgers.add(readings=[reading("D-1", 1, "We say 我这样理解 every day.", 1)])
        self.ledgers.add(
            questions=[restated("我这样理解：We say 我这样理解 every day.", 2, "rec-a1")]
        )
        self.assertEqual(self.state().state, "awaiting answer")

    def test_a_text_that_fits_two_entries_binds_neither_and_is_unresolved(self):
        self.ledgers.add(readings=[reading("D-2", 1, "Keep the old name.", 1)])
        text = "我这样理解：Keep the old name."
        self.ledgers.add(questions=[restated(text, 2, "rec-a1")])
        states = self.ledgers.state()
        self.assertEqual(states[("D-1", 1)].state, "not restated")
        self.assertEqual(states[("D-2", 1)].state, "not restated")
        self.assertEqual(states.unresolved, (Unresolved("rec-a1", text, ("D-1", "D-2")),))

    def test_a_text_that_is_no_stored_reading_binds_nothing_and_is_not_unresolved(self):
        self.ledgers.add(questions=[restated("我这样理解：Rename it.", 2, "rec-a1")])
        states = self.ledgers.state()
        self.assertEqual(states[("D-1", 1)].state, "not restated")
        self.assertEqual(states.unresolved, ())

    def test_an_empty_body_binds_nothing(self):
        self.ledgers.add(questions=[restated("我这样理解：", 2, "rec-a1")])
        states = self.ledgers.state()
        self.assertEqual(states[("D-1", 1)].state, "not restated")
        self.assertEqual(states.unresolved, ())

    def test_a_question_without_a_marker_is_not_bound_by_text(self):
        self.ledgers.add(questions=[asked("Keep the old name?", 2, "rec-a1")])
        self.assertEqual(self.state().state, "not restated")

    def test_a_version_written_after_the_restatement_is_not_matched(self):
        self.ledgers.readings.unlink()
        self.ledgers.readings.with_name("readings.jsonl.head").unlink()
        self.ledgers.add(readings=[reading("D-1", 1, "Keep the old name.", 3)])
        self.ledgers.add(questions=[restated("我这样理解：Keep the old name.", 2, "rec-a1")])
        states = self.ledgers.state()
        self.assertEqual(states[("D-1", 1)].state, "not restated")
        self.assertEqual(states.unresolved, ())

    def test_only_the_latest_version_before_the_restatement_is_matched(self):
        self.ledgers.add(readings=[reading("D-1", 2, "Rename it.", 2)])
        self.ledgers.add(questions=[restated("我这样理解：Keep the old name.", 3, "rec-a1")])
        states = self.ledgers.state()
        self.assertEqual(states[("D-1", 1)].state, "not restated")
        self.assertEqual(states[("D-1", 2)].state, "not restated")
        self.assertEqual(states.unresolved, ())

    def test_a_later_version_does_not_undo_a_binding_made_before_it(self):
        self.ledgers.add(questions=[restated("我这样理解：Keep the old name.", 2, "rec-a1")])
        self.ledgers.add(readings=[reading("D-1", 2, "Rename it.", 3)])
        states = self.ledgers.state()
        self.assertEqual(states[("D-1", 1)].state, "awaiting answer")
        self.assertEqual(states[("D-1", 2)].state, "not restated")

    def test_a_marked_restatement_keeps_its_marker_binding(self):
        self.ledgers.add(
            questions=[
                restated(
                    "我这样理解：Keep the old name. [D-1 v1]", 2, "rec-a1", entry="D-1", version=1
                )
            ]
        )
        self.assertEqual(self.state().state, "awaiting answer")

    def test_a_marked_restatement_does_not_fall_back_to_its_text(self):
        self.ledgers.add(readings=[reading("D-2", 1, "Rename it.", 1)])
        self.ledgers.add(
            questions=[
                restated(
                    "我这样理解：Keep the old name. [D-2 v1]", 2, "rec-a1", entry="D-2", version=1
                )
            ]
        )
        states = self.ledgers.state()
        self.assertEqual(states[("D-1", 1)].state, "not restated")
        self.assertEqual(states[("D-2", 1)].state, "not restated")

    def test_a_typed_confirmation_after_a_text_bound_restatement_confirms_it(self):
        self.ledgers.add(questions=[restated("我这样理解：Keep the old name.", 2, "rec-a1")])
        self.ledgers.add(words=[said("同意", 3, "rec-w2")])
        state = self.state()
        self.assertEqual(state.state, "confirmed")
        self.assertEqual(state.evidence["how"], "typed")
        self.assertEqual(state.evidence["answer"][0], "rec-w2")

    def test_a_typed_rejection_after_a_text_bound_restatement_blocks_promotion(self):
        self.ledgers.add(questions=[restated("我这样理解：Keep the old name.", 2, "rec-a1")])
        self.ledgers.add(
            words=[
                said("不认可", 3, "rec-w2"),
                *[said(f"another thing {n}", 4 + n, f"rec-x{n}") for n in range(5)],
            ]
        )
        self.assertEqual(self.state().state, "awaiting answer")

    def test_a_typed_confirmation_after_two_text_bound_restatements_confirms_neither(self):
        self.ledgers.add(readings=[reading("D-2", 1, "Rename it.", 1)])
        self.ledgers.add(
            questions=[
                restated("我这样理解：Keep the old name.", 2, "rec-a1", 0),
                restated("我这样理解：Rename it.", 2, "rec-a1", 1),
            ]
        )
        self.ledgers.add(words=[said("同意", 3, "rec-w2")])
        states = self.ledgers.state()
        self.assertEqual(states[("D-1", 1)].state, "awaiting answer")
        self.assertEqual(states[("D-2", 1)].state, "awaiting answer")

    def test_unresolved_restatements_keep_question_log_order(self):
        self.ledgers.add(
            readings=[
                reading("D-2", 1, "Same text.", 1),
                reading("D-3", 1, "Same text.", 1),
            ]
        )
        self.ledgers.add(
            questions=[
                restated("我这样理解：Same text.", 2, "rec-a1", 0),
                restated("我这样理解：Same text.", 3, "rec-a2", 0),
            ]
        )
        states = self.ledgers.state()
        self.assertEqual(
            states.unresolved,
            (
                Unresolved("rec-a1", "我这样理解：Same text.", ("D-2", "D-3")),
                Unresolved("rec-a2", "我这样理解：Same text.", ("D-2", "D-3")),
            ),
        )

    def test_the_case_of_the_reading_must_match(self):
        self.ledgers.add(questions=[restated("我这样理解：keep the old name.", 2, "rec-a1")])
        states = self.ledgers.state()
        self.assertEqual(states[("D-1", 1)].state, "not restated")
        self.assertEqual(states.unresolved, ())

    def test_cjk_whitespace_is_collapsed_before_comparing(self):
        self.ledgers.readings.unlink()
        self.ledgers.readings.with_name("readings.jsonl.head").unlink()
        self.ledgers.add(readings=[reading("D-1", 1, "把旧名字留着。", 1)])
        self.ledgers.add(questions=[restated("我这样理解：把旧名字 留着。", 2, "rec-a1")])
        self.assertEqual(self.state().state, "awaiting answer")

    def test_a_partial_marker_does_not_fall_back_to_its_text(self):
        row = restated("我这样理解：Keep the old name.", 2, "rec-a1") | {"entry": "D-1"}
        self.ledgers.add(questions=[row])
        states = self.ledgers.state()
        self.assertEqual(states[("D-1", 1)].state, "not restated")
        self.assertEqual(states.unresolved, ())

    def test_a_typed_rejection_after_two_restatements_of_one_version_blocks_promotion(self):
        self.ledgers.add(
            questions=[
                restated("我这样理解：Keep the old name.", 2, "rec-a1", 0),
                restated("I read this as: Keep the old name.", 3, "rec-a2", 0),
            ]
        )
        self.ledgers.add(
            words=[
                said("不认可", 4, "rec-w2"),
                *[said(f"another thing {n}", 5 + n, f"rec-x{n}") for n in range(5)],
            ]
        )
        self.assertEqual(self.state().state, "awaiting answer")

    def test_a_rejection_after_a_repeated_restatement_identity_blocks_promotion(self):
        row = restated("我这样理解：Keep the old name.", 2, "rec-a1")
        append(self.ledgers.questions, [row, row])
        self.ledgers.add(
            words=[
                said("不认可", 4, "rec-w2"),
                *[said(f"another thing {n}", 5 + n, f"rec-x{n}") for n in range(5)],
            ]
        )
        self.assertEqual(self.state().state, "awaiting answer")

    def test_a_session_restatement_with_a_phrase_inside_its_reading_binds_through_extraction(self):
        self.ledgers.readings.unlink()
        self.ledgers.readings.with_name("readings.jsonl.head").unlink()
        self.ledgers.add(readings=[reading("D-1", 1, "We say 我这样理解 every day.", 1)])
        record = {
            "type": "assistant",
            "uuid": "rec-a1",
            "sessionId": SESSION,
            "timestamp": at(2),
            "message": {
                "role": "assistant",
                "model": "invented-model",
                "content": [{"type": "text", "text": "我这样理解：We say 我这样理解 every day."}],
            },
        }
        path = Path(self.folder.name) / "session.jsonl"
        path.write_text(json.dumps(record) + "\n", encoding="utf-8")
        rows = [shown.entry_for_ledger() for shown in read_claude_code_questions(path).questions]
        append(self.ledgers.questions, rows, key=question_key)
        self.assertEqual(self.state().state, "awaiting answer")


if __name__ == "__main__":
    unittest.main()
