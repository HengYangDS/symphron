"""Approval of a hard-to-undo action, and the cases of the second independent review of
2026-11-21 06:09 that concern the state; on invented ledgers only."""

import tempfile
import unittest

from test_state import Ledgers, append, reading, said, sha, shown, word_key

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

    def test_a_later_answer_refuses_the_action(self):
        first = "Delete ~/projects/old-checkout now? It cannot be undone. [A:D-1 v1]"
        second = "Really delete ~/projects/old-checkout? [A:D-1 v1]"
        self.ledgers.add(
            questions=[
                shown(first, 4, "rec-q2", control="AskUserQuestion"),
                shown(second, 6, "rec-q3", control="AskUserQuestion"),
            ],
            words=[
                said(
                    "批准",
                    5,
                    "rec-a2",
                    source="control",
                    control="AskUserQuestion",
                    question=first,
                ),
                said(
                    "Reject",
                    7,
                    "rec-a3",
                    source="control",
                    control="AskUserQuestion",
                    question=second,
                ),
            ],
        )
        result = self.ledgers.state()[("D-1", 1)]
        self.assertEqual(result.approval, "not granted")
        self.assertEqual(
            result.approval_evidence, {"answer": ("rec-a3", sha("Reject")), "question": "rec-q3"}
        )

    def test_an_approval_question_answered_without_the_approving_option(self):
        ask = "Delete ~/projects/old-checkout now? It cannot be undone. [A:D-1 v1]"
        self.ledgers.add(
            questions=[shown(ask, 4, "rec-q2", control="AskUserQuestion")],
            words=[
                said(
                    "不批准",
                    5,
                    "rec-a2",
                    source="control",
                    control="AskUserQuestion",
                    question=ask,
                )
            ],
        )
        result = self.ledgers.state()[("D-1", 1)]
        self.assertEqual(result.approval, "not granted")
        self.assertEqual(
            result.approval_evidence,
            {"answer": ("rec-a2", sha("不批准")), "question": "rec-q2"},
        )

    def test_a_rejected_approved_version_shows_not_granted(self):
        ask = "Delete ~/projects/old-checkout now? It cannot be undone. [A:D-1 v1]"
        later = "Keep the old name? [D-1 v1]"
        self.ledgers.add(
            questions=[
                shown(ask, 4, "rec-q2", control="AskUserQuestion"),
                shown(later, 6, "rec-q3", entry="D-1", version=1, control="AskUserQuestion"),
            ],
            words=[
                said(
                    "批准", 5, "rec-a2", source="control", control="AskUserQuestion", question=ask
                ),
                said(
                    "不认可",
                    7,
                    "rec-a3",
                    source="control",
                    control="AskUserQuestion",
                    question=later,
                ),
            ],
        )
        result = self.ledgers.state()[("D-1", 1)]
        self.assertEqual(
            (result.state, result.approval, result.approval_evidence),
            ("void", "not granted", {}),
        )

    def test_an_approval_answer_in_another_letter_case_grants(self):
        ask = "Delete ~/projects/old-checkout now? It cannot be undone. [A:D-1 v1]"
        self.ledgers.add(
            questions=[shown(ask, 4, "rec-q2", control="AskUserQuestion")],
            words=[
                said(
                    "approve",
                    5,
                    "rec-a2",
                    source="control",
                    control="AskUserQuestion",
                    question=ask,
                )
            ],
        )
        self.assertEqual(self.ledgers.state()[("D-1", 1)].approval, "granted")

    def test_two_approval_answers_at_one_moment_that_disagree(self):
        first = "Delete ~/projects/old-checkout now? [A:D-1 v1]"
        second = "Really delete ~/projects/old-checkout? [A:D-1 v1]"
        self.ledgers.add(
            questions=[
                shown(first, 4, "rec-q2", control="AskUserQuestion"),
                shown(second, 4, "rec-q3", control="AskUserQuestion", position=1),
            ],
            words=[
                said(
                    "批准",
                    5,
                    "rec-a2",
                    source="control",
                    control="AskUserQuestion",
                    question=first,
                ),
                said(
                    "Reject",
                    5,
                    "rec-a3",
                    source="control",
                    control="AskUserQuestion",
                    question=second,
                ),
            ],
        )
        with self.assertRaises(StateFault):
            self.ledgers.state()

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
        self.assertEqual(self.ledgers.state()[("D-1", 1)].state, "awaiting answer")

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
