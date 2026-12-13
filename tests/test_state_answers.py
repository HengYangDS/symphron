"""Cases from the independent review of the agreement state, 2026-12-13: which answer decides,
the guard from the criteria, what stops, the store, wrapped text and indexing; on invented ledgers
only."""

import tempfile
import time
import unittest

from test_state import Ledgers, at, reading, said, shown

from symphron.record import Reading, StateFault, collapse, store_readings


class AnswersFromEveryChannel(unittest.TestCase):
    """Which answer decides a version, whatever channel it came through (review 2, 4, 5)."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.ledgers.add(words=[said("Keep the old name.", 0, "rec-w1")], readings=[reading()])
        self.question = "Keep the old name? [D-1 v1]"

    def tearDown(self):
        self.folder.cleanup()

    def shown_question(self, minute=2, text=None, control="AskUserQuestion"):
        self.ledgers.add(
            questions=[
                shown(
                    text or self.question,
                    minute,
                    "rec-q1",
                    entry="D-1",
                    version=1,
                    control=control,
                )
            ]
        )

    def restated(self, minute=2, text="我这样理解：Keep the old name. [D-1 v1]"):
        self.ledgers.add(
            questions=[shown(text, minute, "rec-r1", kind="restatement", entry="D-1", version=1)]
        )

    def answered(self, text, minute, record, *, control="AskUserQuestion", question=None):
        self.ledgers.add(
            words=[
                said(
                    text,
                    minute,
                    record,
                    source="control",
                    control=control,
                    question=question or self.question,
                )
            ]
        )

    def typed(self, text, minute, record):
        self.ledgers.add(words=[said(text, minute, record)])

    def state(self):
        return self.ledgers.state()[("D-1", 1)]

    def test_a_control_rejection_then_a_later_typed_confirmation(self):
        self.shown_question()
        self.answered("不认可", 3, "rec-a1")
        self.restated(4)
        self.typed("同意", 5, "rec-t1")
        self.assertEqual(self.state().state, "confirmed")

    def test_a_typed_confirmation_then_a_later_control_rejection(self):
        self.restated(2)
        self.typed("同意", 3, "rec-t1")
        self.shown_question(4)
        self.answered("不认可", 5, "rec-a1")
        self.assertEqual(self.state().state, "void")

    def test_two_answers_at_one_moment_that_disagree(self):
        other = "Is the old name final? [D-1 v1]"
        self.shown_question(2)
        self.ledgers.add(
            questions=[
                shown(
                    other,
                    2,
                    "rec-q1",
                    entry="D-1",
                    version=1,
                    control="AskUserQuestion",
                    position=1,
                )
            ]
        )
        self.answered("不认可", 5, "rec-a1")
        self.answered("认可", 5, "rec-a1", question=other)
        with self.assertRaises(StateFault):
            self.state()

    def test_a_control_answer_with_a_full_stop_confirms(self):
        self.shown_question()
        self.answered("认可这一版。", 3, "rec-a1")
        self.assertEqual(self.state().state, "confirmed")

    def test_a_typed_agreement_with_a_full_stop_confirms(self):
        self.restated(2)
        self.typed("同意。", 3, "rec-t1")
        self.assertEqual(self.state().state, "confirmed")

    def test_a_typed_agreement_that_runs_on_in_words_confirms_nothing(self):
        self.restated(2)
        self.typed("同意，但第三句要改", 3, "rec-t1")
        self.assertEqual(self.state().state, "awaiting answer")

    def test_answers_in_another_session_bind_nothing(self):
        self.restated(2)
        self.shown_question(2)
        elsewhere = {"session": "sess-other"}
        self.ledgers.add(
            words=[
                said("同意", 3, "rec-t1") | elsewhere,
                said(
                    "认可",
                    3,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=self.question,
                )
                | elsewhere,
            ]
        )
        self.assertEqual(self.state().state, "awaiting answer")

    def test_a_control_answer_with_a_trailing_comma_confirms(self):
        self.shown_question()
        self.answered("对，", 3, "rec-a1")
        self.assertEqual(self.state().state, "confirmed")


class TheGuardForAnotherQuestion(unittest.TestCase):
    """The guard belongs to a choice control; the criteria name the forms (review 1)."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.ledgers.add(words=[said("Keep the old name.", 0, "rec-w1")], readings=[reading()])
        self.question = "Keep the old name? [D-1 v1]"

    def tearDown(self):
        self.folder.cleanup()

    def held(self, agent, control):
        self.ledgers.add(
            questions=[
                shown("Shall I publish it?", 2, "rec-q1", position=0) | {"agent": agent},
                shown(
                    self.question,
                    2,
                    "rec-q1",
                    entry="D-1",
                    version=1,
                    control=control,
                    position=1,
                )
                | {"agent": agent},
            ],
            words=[
                said(
                    "认可这一版",
                    3,
                    "rec-a1",
                    source="control",
                    control=control,
                    question=self.question,
                )
                | {"agent": agent}
            ],
        )
        return self.ledgers.state()[("D-1", 1)]

    def test_a_form_answer_after_another_question_confirms(self):
        result = self.held("hermes", "clarify")
        self.assertEqual(result.state, "confirmed")
        self.assertNotIn("rec-a1", result.to_verify)

    def test_a_choice_answer_after_another_question_is_reported(self):
        result = self.held("claude-code", "mcp__ccd_turn__wrap_up")
        self.assertEqual(result.state, "awaiting answer")
        self.assertIn("rec-a1", result.to_verify)

    def test_a_control_the_criteria_do_not_name_gets_the_guard(self):
        result = self.held("claude-code", "a_control_nobody_listed")
        self.assertEqual(result.state, "awaiting answer")
        self.assertIn("rec-a1", result.to_verify)


class WhatStops(unittest.TestCase):
    """Unknown or ambiguous structure stops the computation (review 6, 7)."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.ledgers.add(words=[said("Keep the old name.", 0, "rec-w1")], readings=[reading()])

    def tearDown(self):
        self.folder.cleanup()

    def test_a_control_reply_without_its_question(self):
        self.ledgers.add(
            words=[said("认可", 3, "rec-a1", source="control", control="AskUserQuestion")]
        )
        with self.assertRaises(StateFault):
            self.ledgers.state()

    def test_buttons_offered_without_an_ask_bind_nothing(self):
        self.ledgers.add(
            words=[said("认可", 3, "rec-a1", source="control", control="a_choice", question="")]
        )
        self.assertEqual(self.ledgers.state()[("D-1", 1)].state, "not restated")

    def test_a_control_reply_without_its_control(self):
        entry = said("认可", 3, "rec-a1", source="control", control="AskUserQuestion")
        entry = {key: value for key, value in entry.items() if key != "control"}
        entry["question"] = "Keep the old name? [D-1 v1]"
        self.ledgers.add(words=[entry])
        with self.assertRaises(StateFault):
            self.ledgers.state()

    def test_a_question_that_names_two_versions_binds_none(self):
        text = "Keep the old name, or write in capitals? [D-1 v1] [D-2 v1]"
        self.ledgers.add(
            readings=[reading(entry="D-2", text="Write in capitals.")],
            questions=[shown(text, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion")],
            words=[
                said(
                    "认可这一版",
                    3,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=text,
                )
            ],
        )
        states = self.ledgers.state()
        self.assertEqual(states[("D-1", 1)].state, "awaiting answer")
        self.assertIn("rec-a1", states[("D-1", 1)].to_verify)
        self.assertIn("rec-a1", states[("D-2", 1)].to_verify)


class ReadingsStore(unittest.TestCase):
    """The store refuses what the computation refuses (review 8)."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def written(self):
        return self.ledgers.readings.read_text() if self.ledgers.readings.exists() else ""

    def test_a_reading_with_a_time_without_a_zone_is_refused(self):
        bad = Reading("D-1", 1, "Keep the old name.", "2031-01-02T03:00:00")
        with self.assertRaises(StateFault):
            store_readings(self.ledgers.readings, [bad])
        self.assertEqual(self.written(), "")

    def test_a_reading_whose_identifier_holds_a_space(self):
        bad = Reading("D 1", 1, "Keep the old name.", at(1))
        with self.assertRaises(StateFault):
            store_readings(self.ledgers.readings, [bad])
        self.assertEqual(self.written(), "")

    def test_every_stored_reading_computes(self):
        store_readings(self.ledgers.readings, [reading()])
        states = self.ledgers.state()
        self.assertEqual(states[("D-1", 1)].state, "not restated")


class AReadingWrappedBetweenChineseCharacters(unittest.TestCase):
    """A line wrap is not a space between two Chinese characters (review 3)."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.text = "把旧名字留着，记得做完再报告。"
        self.ledgers.add(
            words=[said(self.text, 0, "rec-w1")],
            readings=[Reading("D-1", 1, self.text, at(1))],
        )

    def tearDown(self):
        self.folder.cleanup()

    def test_a_restatement_wrapped_between_two_chinese_characters(self):
        self.ledgers.add(
            questions=[
                shown(
                    "我这样理解：把旧名字留着，记得\n做完再报告。[D-1 v1]",
                    2,
                    "rec-r1",
                    kind="restatement",
                    entry="D-1",
                    version=1,
                )
            ]
        )
        self.assertEqual(self.ledgers.state()[("D-1", 1)].state, "awaiting answer")

    def test_a_typed_confirmation_of_a_wrapped_restatement(self):
        self.ledgers.add(
            questions=[
                shown(
                    "我这样理解：把旧名字留着，记得\n做完再报告。[D-1 v1]",
                    2,
                    "rec-r1",
                    kind="restatement",
                    entry="D-1",
                    version=1,
                )
            ],
            words=[said("同意", 3, "rec-t1")],
        )
        self.assertEqual(self.ledgers.state()[("D-1", 1)].state, "confirmed")


class ManyVersions(unittest.TestCase):
    """The computation does not rescan the ledger for each version (review 11)."""

    def test_sixteen_thousand_versions_compute_within_two_seconds(self):
        with tempfile.TemporaryDirectory() as folder:
            ledgers = Ledgers(folder)
            store_readings(
                ledgers.readings,
                [Reading(f"D-{number}", 1, f"Text {number}.", at(1)) for number in range(16000)],
            )
            started = time.perf_counter()
            states = ledgers.state()
            took = time.perf_counter() - started
        self.assertEqual(len(states), 16000)
        self.assertLess(took, 2.0)


class WrapsBetweenScripts(unittest.TestCase):
    """Which wraps are joined with nothing: only between characters written without spaces."""

    def test_which_wraps_are_joined(self):
        self.assertEqual(collapse("记得\n做完"), "记得做完")
        self.assertEqual(collapse("\U00020000\n\U00020001"), "\U00020000\U00020001")
        self.assertEqual(collapse("ＡＢ\nＣＤ"), "ＡＢ ＣＤ")
        self.assertEqual(collapse("\u3131\n\u3134"), "\u3131 \u3134")
        self.assertEqual(collapse("keep  it\n going"), "keep it going")
