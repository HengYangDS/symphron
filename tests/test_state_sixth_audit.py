"""Agreement-state cases from the sixth audit, 2026-12-28; on invented ledgers only."""

import tempfile
import unittest

from test_state import Ledgers, reading, said, shown


class SixthAudit(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.ledgers.add(words=[said("Keep the old name.", 0, "rec-w1")], readings=[reading()])

    def tearDown(self):
        self.folder.cleanup()

    def state(self, key=("D-1", 1)):
        return self.ledgers.state()[key]

    def test_a_relayed_word_does_not_hide_a_restatement_from_a_typed_confirmation(self):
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
                said("relayed elsewhere", 3, "rec-y1", source="relayed"),
                said("认可", 4, "rec-t1"),
            ],
        )
        self.assertEqual(self.state().state, "confirmed")

    def test_a_relayed_word_does_not_hide_a_prose_question_from_a_control_answer(self):
        question = "Keep the old name? [D-1 v1]"
        control = "mcp__ccd_turn__wrap_up"
        self.ledgers.add(
            questions=[
                shown("Is the build green?", 2, "rec-p1"),
                shown(
                    question,
                    2,
                    "rec-q1",
                    entry="D-1",
                    version=1,
                    control=control,
                    position=1,
                ),
            ],
            words=[
                said("relayed elsewhere", 3, "rec-y1", source="relayed"),
                said(
                    "认可这一版",
                    4,
                    "rec-a1",
                    source="control",
                    control=control,
                    question=question,
                ),
            ],
        )
        result = self.state()
        self.assertEqual(result.state, "awaiting answer")
        self.assertIn("rec-a1", result.to_verify)

    def test_a_typed_rejection_blocks_promotion_with_a_question_in_the_turn(self):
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
                shown("Or keep the new one?", 2, "rec-r1", position=1),
            ],
            words=[
                said("不认可", 3, "rec-t1"),
                *[said(f"another thing {n}", 4 + n, f"rec-x{n}") for n in range(5)],
            ],
        )
        self.assertEqual(self.state().state, "awaiting answer")

    def test_a_typed_rejection_blocks_promotion_when_a_question_followed_the_restatement(self):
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
                    "Keep the old name? [D-1 v1]",
                    3,
                    "rec-q1",
                    entry="D-1",
                    version=1,
                    control="AskUserQuestion",
                ),
            ],
            words=[
                said("不认可", 4, "rec-t1"),
                *[said(f"another thing {n}", 5 + n, f"rec-x{n}") for n in range(5)],
            ],
        )
        self.assertEqual(self.state().state, "awaiting answer")
