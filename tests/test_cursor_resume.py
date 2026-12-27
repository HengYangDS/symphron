"""The resume plan a cursor gives, and the walker's reading of saved state. Invented shapes only."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from test_extract_claude_code import user

from symphron.extraction import Cursor, Extraction, QuestionLog, claude_code, read_claude_code


class ResumePlan(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "session.jsonl"
        self.path.write_text('{"type": "user", "uuid": "u-1"}\n', encoding="utf-8")
        self.line = self.path.read_bytes()
        self.end = len(self.line)
        self.stamp = (self.end, self.end, hashlib.sha256(self.line).hexdigest())

    def test_an_empty_cursor_starts_at_the_beginning(self):
        plan = Cursor().resume(self.path, self.end)
        self.assertEqual((plan.begins, plan.start, plan.boundary), (0, 0, 0))
        self.assertEqual((plan.state, plan.replay_state), ({}, {}))
        self.assertEqual(plan.stored, (0, 0, ""))

    def test_a_matching_cursor_starts_after_its_last_line(self):
        state = {"asked": {}, "seen": {"k": "m"}}
        cursor = Cursor(self.end, self.end, self.stamp[2], state)
        plan = cursor.resume(self.path, self.end)
        self.assertEqual((plan.begins, plan.start, plan.boundary), (self.end, self.end, 0))
        self.assertEqual(plan.state, state)

    def test_a_rewritten_record_starts_over(self):
        cursor = Cursor(self.end, self.end, "0" * 64, {"seen": {}})
        plan = cursor.resume(self.path, self.end)
        self.assertEqual((plan.begins, plan.start, plan.boundary), (0, 0, 0))
        self.assertEqual(plan.state, {})

    def test_a_state_without_marks_rebuilds_up_to_the_cursor(self):
        state = {"asked": {}, "asked_questions": {}, "offered": None, "held": []}
        cursor = Cursor(self.end, self.end, self.stamp[2], state)
        plan = cursor.resume(self.path, self.end)
        self.assertEqual((plan.begins, plan.start, plan.boundary), (self.end, 0, self.end))
        self.assertEqual((plan.state, plan.replay_state), (state, {}))

    def test_an_unfinished_rebuild_continues_from_its_progress(self):
        boundary = (self.end, self.end, self.stamp[2])
        state = {"asked": {}, "seen": {}, "held": []}
        cursor = Cursor(self.end, self.end, self.stamp[2], state, boundary, True, 5)
        plan = cursor.resume(self.path, self.end)
        self.assertEqual((plan.begins, plan.start, plan.boundary), (self.end, 5, self.end))
        self.assertEqual(plan.replay_state, state)
        self.assertEqual(plan.stored, boundary)

    def test_an_old_boundary_without_replay_rebuilds_from_the_start(self):
        state = {"asked": {}}
        cursor = Cursor(self.end, self.end, self.stamp[2], state, self.stamp, False, 0)
        plan = cursor.resume(self.path, self.end)
        self.assertEqual((plan.start, plan.boundary), (0, self.end))
        self.assertEqual(plan.replay_state, {})

    def test_a_finished_plan_builds_the_next_cursor(self):
        plan = Cursor().resume(self.path, self.end)
        state = {"seen": {"k": "m"}}
        after = plan.finished(self.end, b'{"x": 1}\n', state)
        self.assertEqual(after.offset, self.end)
        self.assertEqual(after.last_length, len(b'{"x": 1}\n'))
        self.assertEqual(after.last_sha256, hashlib.sha256(b'{"x": 1}\n').hexdigest())
        self.assertEqual(after.state, state)
        self.assertEqual((after.stored, after.replay, after.progress), ((0, 0, ""), False, 0))

    def test_a_finished_plan_with_no_line_keeps_the_last_line_it_knew(self):
        cursor = Cursor(self.end, self.end, self.stamp[2], {"seen": {}})
        plan = cursor.resume(self.path, self.end)
        after = plan.finished(self.end, b"", {"seen": {}})
        self.assertEqual(after.last_length, self.end)
        self.assertEqual(after.last_sha256, self.stamp[2])

    def test_an_unfinished_plan_keeps_the_boundary_and_the_old_offset(self):
        cursor = Cursor(self.end, self.end, self.stamp[2], {"asked": {}})
        plan = cursor.resume(self.path, self.end)
        state = {"seen": {"a": "b"}}
        after = plan.unfinished(7, state)
        self.assertEqual(after.offset, self.end)
        self.assertEqual(after.stored, self.stamp)
        self.assertEqual((after.replay, after.progress, after.state), (True, 7, state))


class WalkerState(unittest.TestCase):
    def test_saved_state_is_read_by_the_walker(self):
        self.assertEqual(
            claude_code.ClaudeCodeRecord.kept_state({"state": {"asked": {}}}), {"asked": {}}
        )
        self.assertIsNone(
            claude_code.ClaudeCodeRecord.kept_state(
                {"words": {"asked": {}}, "questions": {"held": []}}
            )
        )
        self.assertIsNone(claude_code.ClaudeCodeRecord.kept_state({}))

    def test_marks_are_known_only_when_the_state_has_seen(self):
        self.assertTrue(claude_code.ClaudeCodeRecord.has_marks({"seen": {}}))
        self.assertFalse(claude_code.ClaudeCodeRecord.has_marks({"asked": {}}))

    def test_from_state_round_trips_through_state(self):
        kept = {
            "asked": {"c-1": "AskUserQuestion"},
            "asked_questions": {},
            "offered": None,
            "held": [],
            "seen": {"k": "m"},
        }
        walker = claude_code.ClaudeCodeRecord.from_state(Extraction(), QuestionLog(), kept)
        self.assertEqual(walker.state(), kept)

    def test_an_offer_is_read_by_name_and_written_the_same(self):
        stored = [
            "mcp__ccd_turn__wrap_up",
            "Ship it?",
            ["No", "Yes"],
            "t-1",
            "2031-01-02T03:00:00Z",
        ]
        walker = claude_code.ClaudeCodeRecord.from_state(
            Extraction(), QuestionLog(), {"offered": stored}
        )
        offer = walker.offered
        self.assertEqual(offer.tool, "mcp__ccd_turn__wrap_up")
        self.assertEqual(offer.question, "Ship it?")
        self.assertEqual(offer.labels, frozenset({"No", "Yes"}))
        self.assertEqual(offer.call, "t-1")
        self.assertEqual(offer.timestamp, "2031-01-02T03:00:00Z")
        self.assertEqual(walker.state()["offered"], stored)

    def test_no_offer_is_none(self):
        walker = claude_code.ClaudeCodeRecord.from_state(Extraction(), QuestionLog(), {})
        self.assertIsNone(walker.offered)


class ReadingFromPlan(unittest.TestCase):
    def test_a_rewritten_record_is_read_from_its_start(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            path.write_text(
                json.dumps(user("Hi.", "u-1", origin={"kind": "human"}, promptSource="typed"))
                + "\n",
                encoding="utf-8",
            )
            cursor = Cursor(10, 10, "0" * 64, {"seen": {}})
            found = read_claude_code(path, cursor)
            self.assertEqual(found.began, 0)
            self.assertEqual(found.cursor.offset, path.stat().st_size)
            self.assertEqual([m.text for m in found.messages], ["Hi."])


if __name__ == "__main__":
    unittest.main()
