"""Approval of a hard-to-undo action, and the cases of the independent review of 2026-11-21 00:17;
on invented ledgers only."""

import tempfile
import unittest

from test_state import Ledgers, append, at_seconds, reading, said, sha, shown, word_key

from symphron.record import StateFault


class Approval(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        question = "Delete the old checkout? [D-1 v1]"
        self.ledgers.add(
            words=[
                said("Delete the old checkout.", 0, "rec-w1"),
                said(
                    "认可这一版",
                    3,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                ),
            ],
            questions=[
                shown(question, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion")
            ],
            readings=[
                reading(text="Delete the old checkout.", action="delete ~/projects/old-checkout")
            ],
        )

    def tearDown(self):
        self.folder.cleanup()

    def test_confirmed_but_not_approved(self):
        result = self.ledgers.state()[("D-1", 1)]
        self.assertEqual((result.state, result.approval), ("confirmed", "not granted"))

    def test_approved(self):
        ask = "Delete ~/projects/old-checkout now? It cannot be undone. [A:D-1 v1]"
        self.ledgers.add(
            questions=[shown(ask, 4, "rec-q2", control="AskUserQuestion")],
            words=[
                said("批准", 5, "rec-a2", source="control", control="AskUserQuestion", question=ask)
            ],
        )
        result = self.ledgers.state()[("D-1", 1)]
        self.assertEqual(result.approval, "granted")
        self.assertEqual(result.approval_evidence["answer"], ("rec-a2", sha("批准")))

    def test_a_reading_without_an_action_needs_no_approval(self):
        self.ledgers.add(readings=[reading(entry="D-2", text="Keep the old name.")])
        self.assertIsNone(self.ledgers.state()[("D-2", 1)].approval)

    def test_a_question_redacted_in_the_words_ledger_still_binds_its_answer(self):
        secret = "Zq8v9Xk2Lm4Np6Qr8St0"
        shown_text = f"Delete the old checkout with key {secret}? [D-1 v1]"
        answer_question = "Delete the old checkout with key [已遮:generic-api-key]? [D-1 v1]"
        with tempfile.TemporaryDirectory() as folder:
            ledgers = Ledgers(folder)
            ledgers.add(
                words=[
                    said("Delete the old checkout.", 0, "rec-w1"),
                    said(
                        "认可这一版",
                        3,
                        "rec-a1",
                        source="control",
                        control="AskUserQuestion",
                        question=answer_question,
                    ),
                ],
                questions=[
                    shown(
                        shown_text, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion"
                    )
                ],
                readings=[reading(text="Delete the old checkout.")],
            )
            self.assertEqual(ledgers.state()[("D-1", 1)].state, "confirmed")

    def test_a_question_shown_redacted_still_binds_its_answer(self):
        shown_text = "Delete the old checkout with key [已遮:generic-api-key]? [D-1 v1]"
        answer_question = "Delete the old checkout with key Zq8v9Xk2Lm4Np6Qr8St0? [D-1 v1]"
        with tempfile.TemporaryDirectory() as folder:
            ledgers = Ledgers(folder)
            ledgers.add(
                words=[
                    said("Delete the old checkout.", 0, "rec-w1"),
                    said(
                        "认可这一版",
                        3,
                        "rec-a1",
                        source="control",
                        control="AskUserQuestion",
                        question=answer_question,
                    ),
                ],
                questions=[
                    shown(
                        shown_text, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion"
                    )
                ],
                readings=[reading(text="Delete the old checkout.")],
            )
            self.assertEqual(ledgers.state()[("D-1", 1)].state, "confirmed")


class ReviewFindings(unittest.TestCase):
    """Each case comes from the independent review of 2026-11-21 00:17."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.ledgers.add(words=[said("Keep the old name.", 0, "rec-w1")], readings=[reading()])

    def tearDown(self):
        self.folder.cleanup()

    def state(self, key=("D-1", 1)):
        return self.ledgers.state()[key]

    def test_an_answer_not_later_than_its_question_confirms_nothing(self):
        question = "Keep the old name? [D-1 v1]"
        q = shown(question, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion") | {
            "timestamp": at_seconds(2, 0.5)
        }
        a = said(
            "Yes", 2, "rec-a1", source="control", control="AskUserQuestion", question=question
        ) | {"timestamp": at_seconds(2, 0)}
        self.ledgers.add(questions=[q], words=[a])
        self.assertNotEqual(self.state().state, "confirmed")

    def test_an_answer_at_the_same_time_as_the_reading_confirms_nothing(self):
        self.ledgers.add(readings=[reading(version=2, minute=5)])
        question = "Keep the old name? [D-1 v2]"
        self.ledgers.add(
            questions=[
                shown(question, 5, "rec-q1", entry="D-1", version=2, control="AskUserQuestion")
            ],
            words=[
                said(
                    "Yes",
                    5,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                )
            ],
        )
        self.assertNotEqual(self.state(("D-1", 2)).state, "confirmed")

    def test_an_answer_names_the_call_that_asked_it(self):
        question = "Keep the old name? [D-1 v1]"
        self.ledgers.add(
            questions=[
                shown(question, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion")
                | {"call_id": "toolu_1"},
                shown(question, 3, "rec-q2", entry="D-1", version=1, control="AskUserQuestion")
                | {"call_id": "toolu_2"},
            ],
            words=[
                said(
                    "Yes",
                    4,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                )
                | {"asked_in": "toolu_1"}
            ],
        )
        self.assertEqual(self.state().evidence.get("question"), "rec-q1")

    def test_two_same_questions_without_a_call_bind_nothing(self):
        question = "Keep the old name? [D-1 v1]"
        self.ledgers.add(
            questions=[
                shown(question, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion"),
                shown(question, 3, "rec-q2", entry="D-1", version=1, control="AskUserQuestion"),
            ],
            words=[
                said(
                    "Yes",
                    4,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                )
            ],
        )
        self.assertNotEqual(self.state().state, "confirmed")

    def test_a_prose_question_in_an_earlier_record_of_the_turn(self):
        self.ledgers.add(
            questions=[
                shown("Is the build green?", 2, "rec-p1"),
                shown(
                    "Keep the old name? [D-1 v1]",
                    3,
                    "rec-q1",
                    entry="D-1",
                    version=1,
                    control="mcp__ccd_turn__wrap_up",
                ),
            ],
            words=[
                said(
                    "Yes",
                    4,
                    "rec-a1",
                    source="control",
                    control="mcp__ccd_turn__wrap_up",
                    question="Keep the old name? [D-1 v1]",
                )
            ],
        )
        self.assertNotEqual(self.state().state, "confirmed")
        self.assertIn("rec-a1", self.state().to_verify)

    def test_a_typed_yes_after_a_record_that_also_restated_an_unstored_version(self):
        self.ledgers.add(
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
                    "我这样理解：二。[D-1 v2]",
                    2,
                    "rec-r1",
                    kind="restatement",
                    entry="D-1",
                    version=2,
                    position=1,
                ),
            ],
            words=[said("Yes", 3, "rec-t1")],
        )
        self.assertNotEqual(self.state().state, "confirmed")

    def test_one_typed_message_after_two_restating_records_confirms_neither(self):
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
                    3,
                    "rec-r2",
                    kind="restatement",
                    entry="D-2",
                    version=1,
                ),
            ],
            words=[said("认可 [D-1 v1]", 4, "rec-t1")],
        )
        self.assertNotEqual(self.state(("D-2", 1)).state, "confirmed")

    def test_a_phrase_that_is_only_the_start_of_a_word(self):
        self.ledgers.add(
            questions=[
                shown(
                    "I read this as Keep the old name. [D-1 v1]",
                    2,
                    "rec-r1",
                    kind="restatement",
                    entry="D-1",
                    version=1,
                )
            ],
            words=[said("Yesterday was quiet.", 3, "rec-t1")],
        )
        self.assertNotEqual(self.state().state, "confirmed")

    def test_an_approval_question_that_also_names_another_reading(self):
        self.ledgers.add(
            readings=[reading(entry="D-2", text="Publish it.", action="publish the package")]
        )
        ask = "Delete scratch? [D-1 v1] [A:D-2 v1]"
        self.ledgers.add(
            questions=[shown(ask, 4, "rec-q2", control="AskUserQuestion")],
            words=[
                said("批准", 5, "rec-a2", source="control", control="AskUserQuestion", question=ask)
            ],
        )
        self.assertEqual(self.state(("D-2", 1)).approval, "not granted")

    def test_an_approval_asked_before_the_version_existed(self):
        ask = "Publish it? [A:D-3 v1]"
        self.ledgers.add(
            questions=[shown(ask, 2, "rec-q2", control="AskUserQuestion")],
            readings=[
                reading(entry="D-3", text="Publish it.", minute=3, action="publish the package")
            ],
            words=[
                said("批准", 4, "rec-a2", source="control", control="AskUserQuestion", question=ask)
            ],
        )
        self.assertEqual(self.state(("D-3", 1)).approval, "not granted")

    def test_a_cancel_answer_changes_nothing(self):
        question = "Keep the old name? [D-1 v1]"
        self.ledgers.add(
            questions=[
                shown(question, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion")
            ],
            words=[
                said(
                    "取消",
                    3,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                )
            ],
        )
        self.assertEqual(self.state().state, "awaiting answer")

    def test_an_answer_whose_origin_is_pending_confirms_nothing(self):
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
                    source="pending",
                    control="AskUserQuestion",
                    question=question,
                )
            ],
        )
        self.assertNotEqual(self.state().state, "confirmed")

    def test_a_hash_that_is_not_the_texts_stops_the_computation(self):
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
                | {"sha256": "0" * 64}
            ],
        )
        with self.assertRaises(StateFault):
            self.ledgers.state()

    def test_a_malformed_entry_stops_the_computation(self):
        for bad in ({"entry": [], "version": 1}, {"version": "one", "entry": "D-1"}):
            with self.subTest(bad=bad):
                folder = tempfile.TemporaryDirectory()
                ledgers = Ledgers(folder.name)
                ledgers.add(
                    readings=[reading()],
                    questions=[
                        shown("Keep it? [D-1 v1]", 2, "rec-q1", control="AskUserQuestion") | bad
                    ],
                )
                with self.assertRaises(StateFault):
                    ledgers.state()
                folder.cleanup()

    def test_a_words_entry_without_its_origin_stops_the_computation(self):
        entry = said("Yes", 3, "rec-t1")
        del entry["source"]
        self.ledgers.add(words=[entry])
        with self.assertRaises(StateFault):
            self.ledgers.state()


class SecondReview(unittest.TestCase):
    """Cases from the independent review of the projection, 2026-11-21 06:09, that concern the
    state."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.ledgers.add(words=[said("Keep the old name.", 0, "rec-w1")], readings=[reading()])

    def tearDown(self):
        self.folder.cleanup()

    def test_a_restatement_that_does_not_hold_the_versions_text(self):
        self.ledgers.add(
            readings=[reading(version=2, text="Rename it.", minute=1)],
            questions=[
                shown(
                    "I read this as Keep the old name. [D-1 v2]",
                    2,
                    "rec-r1",
                    kind="restatement",
                    entry="D-1",
                    version=2,
                )
            ],
            words=[said("Yes", 3, "rec-t1")],
        )
        self.assertEqual(self.ledgers.state()[("D-1", 2)].state, "not restated")

    def test_a_question_whose_marker_and_fields_disagree(self):
        self.ledgers.add(
            questions=[
                shown(
                    "Keep other? [D-2 v1]",
                    2,
                    "q",
                    entry="D-1",
                    version=1,
                    control="AskUserQuestion",
                )
            ],
            words=[
                said(
                    "Yes",
                    3,
                    "a",
                    source="control",
                    control="AskUserQuestion",
                    question="Keep other? [D-2 v1]",
                )
            ],
        )
        with self.assertRaises(StateFault):
            self.ledgers.state()

    def test_a_typed_confirmation_tied_in_time_with_another_message(self):
        self.ledgers.add(
            questions=[
                shown(
                    "I read this as Keep the old name. [D-1 v1]",
                    2,
                    "rec-r1",
                    kind="restatement",
                    entry="D-1",
                    version=1,
                )
            ],
            words=[said("No", 3, "rec-t0"), said("Yes", 3, "rec-t1")],
        )
        self.assertNotEqual(self.ledgers.state()[("D-1", 1)].state, "confirmed")

    def test_times_with_and_without_a_zone(self):
        entry = said("Yes", 3, "rec-t1") | {"timestamp": "2031-01-02T03:03:00"}
        self.ledgers.add(words=[entry])
        with self.assertRaises(StateFault):
            self.ledgers.state()

    def test_a_words_entry_whose_text_is_not_text(self):
        entry = said("Yes", 3, "rec-t1")
        entry |= {"text": 7}
        append(self.ledgers.words, [entry], key=word_key)
        with self.assertRaises(StateFault):
            self.ledgers.state()
