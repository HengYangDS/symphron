"""The readings ledger and the agreement state, computed from invented ledgers only."""

import hashlib
import tempfile
import unittest
from pathlib import Path

from symphron.extraction import question_key
from symphron.record import (
    Reading,
    RewrittenWords,
    StateFault,
    append,
    compute,
    store_readings,
    word_key,
)

AGENT, SESSION = "claude-code", "sess-invented"


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def at(minute):
    return f"2031-01-02T03:{minute:02d}:00.000Z"


def said(text, minute, record, *, source="own", control=None, question=None):
    entry = {
        "kind": "words",
        "agent": AGENT,
        "session": SESSION,
        "message_id": record,
        "timestamp": at(minute),
        "source": source,
        "text": text,
        "sha256": sha(text),
        "evidence": "invented",
        "redacted": 0,
    }
    return entry | ({"control": control, "question": question} if control else {})


def shown(
    text, minute, record, *, kind="question", entry=None, version=None, control=None, position=0
):
    row = {
        "kind": kind,
        "agent": AGENT,
        "session": SESSION,
        "message_id": record,
        "timestamp": at(minute),
        "position": position,
        "text": text,
        "sha256": sha(text),
    }
    return row | {
        k: v
        for k, v in (("entry", entry), ("version", version), ("control", control))
        if v is not None
    }


class Ledgers:
    def __init__(self, folder):
        self.words, self.questions, self.readings = (
            Path(folder) / f"{name}.jsonl" for name in ("words", "questions", "readings")
        )

    def add(self, words=(), questions=(), readings=()):
        if words:
            append(self.words, list(words), key=word_key)
        if questions:
            append(self.questions, list(questions), key=question_key)
        if readings:
            store_readings(self.readings, list(readings))

    def state(self):
        return compute(self.words, self.questions, self.readings)


def reading(
    entry="D-1", version=1, text="Keep the old name.", minute=1, *, quotes=("rec-w1",), action=None
):
    return Reading(
        entry=entry,
        version=version,
        text=text,
        written_at=at(minute),
        quotes=tuple(quotes),
        action=action,
    )


class ReadingsLedger(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def test_a_new_version_of_a_reading(self):
        self.ledgers.add(readings=[reading(version=1)])
        self.ledgers.add(readings=[reading(version=2, text="Keep the old name, in capitals.")])
        states = self.ledgers.state()
        self.assertEqual(sorted(states), [("D-1", 1), ("D-1", 2)])
        self.assertEqual(states[("D-1", 1)].sha256, sha("Keep the old name."))

    def test_a_stored_version_comes_back_changed(self):
        self.ledgers.add(readings=[reading()])
        with self.assertRaises(RewrittenWords):
            self.ledgers.add(readings=[reading(text="Something else.")])


class AgreementState(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.ledgers.add(words=[said("Keep the old name.", 0, "rec-w1")], readings=[reading()])

    def tearDown(self):
        self.folder.cleanup()

    def state(self, key=("D-1", 1)):
        return self.ledgers.state()[key]

    def test_a_version_never_shown(self):
        self.assertEqual(self.state().state, "not restated")

    def test_a_version_shown_and_not_yet_answered(self):
        self.ledgers.add(
            questions=[
                shown(
                    "Keep the old name? [D-1 v1]",
                    2,
                    "rec-q1",
                    entry="D-1",
                    version=1,
                    control="AskUserQuestion",
                )
            ]
        )
        self.assertEqual(self.state().state, "awaiting answer")

    def test_shown_long_ago_and_never_answered(self):
        self.ledgers.add(
            questions=[
                shown(
                    "我这样理解：Keep the old name. [D-1 v1]",
                    2,
                    "rec-q1",
                    kind="restatement",
                    entry="D-1",
                    version=1,
                )
            ],
            words=[said(f"another thing {n}", 3 + n, f"rec-x{n}") for n in range(5)],
        )
        self.assertEqual(self.state().state, "not contradicted")

    def test_confirmed_through_a_control(self):
        question = "Keep the old name? [D-1 v1]"
        self.ledgers.add(
            questions=[
                shown(question, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion")
            ],
            words=[
                said(
                    "认可这一版",
                    3,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                )
            ],
        )
        result = self.state()
        self.assertEqual(result.state, "confirmed")
        self.assertEqual(result.evidence["answer"], ("rec-a1", sha("认可这一版")))
        self.assertEqual(result.evidence["question"], "rec-q1")
        self.assertEqual(result.evidence["reading"], sha("Keep the old name."))
        self.assertEqual(result.evidence["how"], "control")

    def test_corrected_through_a_control(self):
        question = "Keep the old name? [D-1 v1]"
        self.ledgers.add(
            questions=[
                shown(question, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion")
            ],
            words=[
                said(
                    "No, use the new one",
                    3,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                )
            ],
        )
        result = self.state()
        self.assertEqual(result.state, "corrected")
        self.assertEqual(result.evidence["answer"], ("rec-a1", sha("No, use the new one")))

    def test_rejected_without_a_correction(self):
        question = "Keep the old name? [D-1 v1]"
        self.ledgers.add(
            questions=[
                shown(question, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion")
            ],
            words=[
                said(
                    "不认可",
                    3,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                )
            ],
        )
        self.assertEqual(self.state().state, "void")

    def test_an_answer_earlier_than_the_reading_confirms_nothing(self):
        question = "Keep the old name? [D-1 v1]"
        self.ledgers.add(
            readings=[reading(version=2, minute=30)],
            questions=[
                shown(
                    question.replace("v1", "v2"),
                    2,
                    "rec-q1",
                    entry="D-1",
                    version=2,
                    control="AskUserQuestion",
                )
            ],
            words=[
                said(
                    "认可这一版",
                    3,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question.replace("v1", "v2"),
                )
            ],
        )
        self.assertEqual(self.state(("D-1", 2)).state, "not restated")

    def test_an_answer_to_an_older_version(self):
        question = "Keep the old name? [D-1 v1]"
        self.ledgers.add(
            readings=[reading(version=2, text="Keep it, in capitals.", minute=2)],
            questions=[
                shown(question, 3, "rec-q1", entry="D-1", version=1, control="AskUserQuestion")
            ],
            words=[
                said(
                    "认可这一版",
                    4,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                )
            ],
        )
        self.assertEqual(self.state(("D-1", 2)).state, "not restated")

    def test_a_typed_confirmation_right_after_one_restatement(self):
        self.ledgers.add(
            questions=[
                shown(
                    "我这样理解：Keep the old name. [D-1 v1]",
                    2,
                    "rec-r1",
                    kind="restatement",
                    entry="D-1",
                    version=1,
                )
            ],
            words=[said("认可", 3, "rec-t1")],
        )
        result = self.state()
        self.assertEqual((result.state, result.evidence["how"]), ("confirmed", "typed"))
        self.assertEqual(result.evidence["answer"], ("rec-t1", sha("认可")))

    def test_an_answer_in_another_letter_case_confirms(self):
        question = "Keep the old name? [D-1 v1]"
        self.ledgers.add(
            questions=[
                shown(question, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion")
            ],
            words=[
                said(
                    "YES",
                    3,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                )
            ],
        )
        self.assertEqual(self.state().state, "confirmed")

    def test_a_rejection_in_another_letter_case_voids_the_version(self):
        question = "Keep the old name? [D-1 v1]"
        self.ledgers.add(
            questions=[
                shown(question, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion")
            ],
            words=[
                said(
                    "no",
                    3,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                )
            ],
        )
        self.assertEqual(self.state().state, "void")

    def test_an_answer_to_verify_blocks_promotion(self):
        self.ledgers.add(
            questions=[
                shown("Is the build green?", 2, "rec-p1"),
                shown(
                    "Keep the old name? [D-1 v1]",
                    2,
                    "rec-q1",
                    entry="D-1",
                    version=1,
                    control="mcp__ccd_turn__wrap_up",
                    position=1,
                ),
            ],
            words=[
                said(
                    "Yes",
                    3,
                    "rec-a1",
                    source="control",
                    control="mcp__ccd_turn__wrap_up",
                    question="Keep the old name? [D-1 v1]",
                ),
                *[said(f"another thing {n}", 4 + n, f"rec-x{n}") for n in range(5)],
            ],
        )
        result = self.state()
        self.assertIn("rec-a1", result.to_verify)
        self.assertEqual(result.state, "awaiting answer")

    def test_a_typed_rejection_blocks_promotion(self):
        self.ledgers.add(
            questions=[
                shown(
                    "我这样理解：Keep the old name. [D-1 v1]",
                    2,
                    "rec-r1",
                    kind="restatement",
                    entry="D-1",
                    version=1,
                )
            ],
            words=[
                said("不认可", 3, "rec-t1"),
                *[said(f"another thing {n}", 4 + n, f"rec-x{n}") for n in range(5)],
            ],
        )
        self.assertEqual(self.state().state, "awaiting answer")

    def test_a_typed_rejection_before_a_later_restatement_does_not_block_promotion(self):
        restated = "我这样理解：Keep the old name. [D-1 v1]"
        self.ledgers.add(
            questions=[
                shown(restated, 2, "rec-r1", kind="restatement", entry="D-1", version=1),
                shown(restated, 4, "rec-r2", kind="restatement", entry="D-1", version=1),
            ],
            words=[
                said("不认可", 3, "rec-t1"),
                *[said(f"another thing {n}", 5 + n, f"rec-x{n}") for n in range(5)],
            ],
        )
        self.assertEqual(self.state().state, "not contradicted")

    def test_a_question_log_row_of_an_unknown_kind_stops_the_computation(self):
        append(self.ledgers.questions, [shown("Anything?", 2, "rec-x", kind="note")])
        with self.assertRaises(StateFault):
            self.ledgers.state()

    def test_a_question_log_row_whose_control_or_call_id_is_not_text_stops_the_computation(self):
        for bad in ({"control": 5}, {"control": ""}, {"call_id": []}):
            with self.subTest(bad=bad):
                folder = tempfile.TemporaryDirectory()
                ledgers = Ledgers(folder.name)
                ledgers.add(words=[said("Keep the old name.", 0, "rec-w1")], readings=[reading()])
                append(ledgers.questions, [shown("Anything?", 2, "rec-x") | bad])
                with self.assertRaises(StateFault):
                    ledgers.state()
                folder.cleanup()

    def test_a_typed_confirmation_after_two_restatements(self):
        self.ledgers.add(
            readings=[reading(entry="D-2", text="Write in capitals.")],
            questions=[
                shown(
                    "我这样理解：Keep the old name. [D-1 v1]",
                    2,
                    "rec-r1",
                    kind="restatement",
                    entry="D-1",
                    version=1,
                ),
                shown(
                    "我这样理解：Write in capitals. [D-2 v1]",
                    2,
                    "rec-r1",
                    kind="restatement",
                    entry="D-2",
                    version=1,
                    position=1,
                ),
            ],
            words=[said("认可，按这个做", 3, "rec-t1")],
        )
        self.assertEqual(self.state().state, "awaiting answer")
        self.assertEqual(self.state(("D-2", 1)).state, "awaiting answer")

    def test_a_typed_confirmation_that_is_not_the_persons_own(self):
        self.ledgers.add(
            questions=[
                shown(
                    "我这样理解：Keep the old name. [D-1 v1]",
                    2,
                    "rec-r1",
                    kind="restatement",
                    entry="D-1",
                    version=1,
                )
            ],
            words=[said("认可，按这个做", 3, "rec-t1", source="pending")],
        )
        self.assertEqual(self.state().state, "awaiting answer")

    def test_a_typed_confirmation_that_is_not_the_first_message_after(self):
        self.ledgers.add(
            questions=[
                shown(
                    "我这样理解：Keep the old name. [D-1 v1]",
                    2,
                    "rec-r1",
                    kind="restatement",
                    entry="D-1",
                    version=1,
                )
            ],
            words=[said("wait", 3, "rec-t0"), said("认可，按这个做", 4, "rec-t1")],
        )
        self.assertEqual(self.state().state, "awaiting answer")

    def test_an_answer_that_may_belong_to_another_question(self):
        self.ledgers.add(
            questions=[
                shown("Shall I publish it?", 2, "rec-q1", position=0),
                shown(
                    "Keep the old name? [D-1 v1]",
                    2,
                    "rec-q1",
                    entry="D-1",
                    version=1,
                    control="mcp__ccd_turn__wrap_up",
                    position=1,
                ),
            ],
            words=[
                said(
                    "认可这一版",
                    3,
                    "rec-a1",
                    source="control",
                    control="mcp__ccd_turn__wrap_up",
                    question="Keep the old name? [D-1 v1]",
                )
            ],
        )
        result = self.state()
        self.assertEqual(result.state, "awaiting answer")
        self.assertIn("rec-a1", result.to_verify)

    def test_a_hand_written_state(self):
        self.ledgers.add(
            questions=[
                shown(
                    "Keep the old name? [D-1 v1]",
                    2,
                    "rec-q1",
                    entry="D-1",
                    version=1,
                    control="AskUserQuestion",
                )
            ],
            words=[
                said(
                    "认可这一版",
                    3,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question="Some other question",
                )
            ],
        )
        (Path(self.folder.name) / "readings.jsonl.state.jsonl").write_text(
            '{"entry": "D-1", "version": 1, "state": "confirmed"}\n'
        )
        self.assertEqual(self.state().state, "awaiting answer")


def at_seconds(minute, second):
    return f"2031-01-02T03:{minute:02d}:{second:06.3f}Z"


def projected(body, counts, *lines):
    """The whole projection text of a body: its two header lines, then the given section lines.

    The body must be the adopted, rendered body file, whose bytes are the digest the projection
    prints."""
    digest = hashlib.sha256(Path(body).read_bytes()).hexdigest()[:8]
    return (
        f"Record {body} (sha {digest}); {counts}."
        " Basis is the person's verified words and confirmed readings; act on it. To confirm: act"
        " only in ways that can be undone. Read the body for anything shortened or cut. The body is"
        " generated: change an item only with `symphron item`, never by editing the body.\n"
        "Precedence when items conflict: an item the person has explicitly withdrawn or replaced"
        " no longer counts; among the rest, a decision not to reopen and any safety or credential"
        " boundary come first, then the later of two of the person's words, then goals over"
        " tasks.\n" + "\n".join(lines)
    )
