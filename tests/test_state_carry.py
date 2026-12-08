"""Cases from the independent review of the agreement state after it was carried onto the
released base, 2026-12-08; on invented ledgers only."""

import tempfile
import unittest

from test_state import Ledgers, at, at_seconds, reading, said, sha, shown

from symphron.record import append
from symphron.state import StateFault


class Carry(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.ledgers.add(words=[said("Keep the old name.", 0, "rec-w1")], readings=[reading()])

    def tearDown(self):
        self.folder.cleanup()

    def state(self, key=("D-1", 1)):
        return self.ledgers.state()[key]

    def restated(
        self, minute=2, record="rec-r1", text="我这样理解：Keep the old name. [D-1 v1]", version=1
    ):
        self.ledgers.add(
            questions=[
                shown(
                    text,
                    minute,
                    record,
                    kind="restatement",
                    entry="D-1",
                    version=version,
                )
            ]
        )

    def test_words_that_are_not_the_persons_do_not_make_it_not_contradicted(self):
        self.restated()
        for n in range(5):
            self.ledgers.add(words=[said("relayed elsewhere", 3 + n, f"rec-{n}", source="relayed")])
        self.assertEqual(self.state().state, "awaiting answer")

    def test_words_from_another_session_do_not_make_it_not_contradicted(self):
        self.restated()
        self.ledgers.add(
            words=[
                said("other session", 3 + n, f"rec-{n}") | {"session": "sess-other"}
                for n in range(5)
            ]
        )
        self.assertEqual(self.state().state, "awaiting answer")

    def test_a_second_showing_starts_the_count_again(self):
        self.restated()
        self.ledgers.add(words=[said("one more thing", 3 + n, f"rec-{n}") for n in range(5)])
        self.assertEqual(self.state().state, "not contradicted")
        self.restated(minute=10, record="rec-r2")
        result = self.state()
        self.assertEqual(result.state, "awaiting answer")
        self.assertEqual(result.evidence["shown"], "rec-r2")

    def test_a_time_without_a_zone_stops_the_computation(self):
        self.ledgers.add(
            questions=[shown("Keep the old name? [D-1 v1]", 2, "rec-q1", entry="D-1", version=1)]
        )
        line = {
            "kind": "question",
            "agent": "claude-code",
            "session": "sess-invented",
            "message_id": "rec-z",
            "timestamp": "2031-01-02T03:05:00",
            "position": 0,
            "text": "no zone",
            "sha256": sha("no zone"),
        }
        append(self.ledgers.questions, [line])
        with self.assertRaises(StateFault):
            self.ledgers.state()

    def test_a_restatement_that_does_not_hold_the_version_text_binds_nothing(self):
        self.ledgers.add(readings=[reading(version=2, text="Rename it.", minute=1)])
        self.restated(text="我这样理解：Keep the old name. [D-1 v2]", version=2)
        self.ledgers.add(words=[said("认可", 3, "rec-t1")])
        self.assertEqual(self.state(("D-1", 2)).state, "not restated")

    def test_two_person_messages_at_one_moment_confirm_nothing(self):
        self.restated()
        self.ledgers.add(
            words=[
                said("No", 3, "rec-a1").__class__(
                    **{**said("No", 3, "rec-a1"), "timestamp": at_seconds(3, 0)}
                ),
                said("Yes", 3, "rec-a2").__class__(
                    **{**said("Yes", 3, "rec-a2"), "timestamp": at_seconds(3, 0)}
                ),
            ]
        )
        self.assertNotEqual(self.state().state, "confirmed")

    def test_a_version_stored_twice_stops_the_computation(self):
        line = {
            "kind": "reading",
            "entry": "D-1",
            "version": 1,
            "text": "Rename it.",
            "sha256": sha("Rename it."),
            "written_at": at(2),
            "quotes": ["rec-w1"],
        }
        append(self.ledgers.readings, [line])
        with self.assertRaises(StateFault):
            self.ledgers.state()

    def test_two_questions_with_one_text_are_reported_to_verify(self):
        question = "Keep the old name? [D-1 v1]"
        self.ledgers.add(
            questions=[
                shown(question, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion"),
                shown(
                    question,
                    2,
                    "rec-q2",
                    entry="D-1",
                    version=1,
                    control="AskUserQuestion",
                    position=1,
                ),
            ]
        )
        self.ledgers.add(
            words=[
                said(
                    "Yes",
                    4,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                )
            ]
        )
        result = self.ledgers.state()
        self.assertEqual(result[("D-1", 1)].to_verify, ["rec-a1"])

    def test_a_typed_confirmation_with_another_question_in_the_turn_confirms_nothing(self):
        self.restated()
        self.ledgers.add(questions=[shown("Or keep the new one?", 2, "rec-q9")])
        self.ledgers.add(words=[said("认可", 3, "rec-t1")])
        self.assertNotEqual(self.state().state, "confirmed")

    def test_an_approval_question_naming_a_version_without_an_action_grants_nothing(self):
        question = "Do it? [A:D-1 v1]"
        self.ledgers.add(
            questions=[
                shown(question, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion")
            ],
            words=[
                said(
                    "批准",
                    3,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                )
            ],
        )
        result = self.state()
        self.assertIsNone(result.approval)
        self.assertFalse(result.approval_evidence)

    def test_a_confirmed_version_stays_confirmed_after_a_later_question(self):
        question = "Keep the old name? [D-1 v1]"
        self.ledgers.add(
            questions=[
                shown(question, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion")
            ],
            words=[
                said(
                    "Yes",
                    3,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                )
            ],
        )
        self.ledgers.add(
            questions=[
                shown(question, 5, "rec-q2", entry="D-1", version=1, control="AskUserQuestion")
            ],
            words=[
                said(
                    "No, other",
                    6,
                    "rec-a2",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                )
            ],
        )
        self.assertEqual(self.state().state, "confirmed")


if __name__ == "__main__":
    unittest.main()
