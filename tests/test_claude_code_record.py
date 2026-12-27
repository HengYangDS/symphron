"""The Claude Code record walker: one duplicate-record rule and one state over both readers."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from symphron.extraction import (
    Cursor,
    Extraction,
    QuestionLog,
    UnknownFormat,
    claude_code,
    read_claude_code,
    read_claude_code_questions,
)

SESSION = "11111111-2222-3333-4444-555555555555"
ASK = {"questions": [{"question": "Keep it?", "header": "Scope"}]}


def assistant(uuid, *blocks, **extra):
    return {
        "type": "assistant",
        "uuid": uuid,
        "sessionId": SESSION,
        "timestamp": "2031-01-02T03:04:05.000Z",
        "message": {"role": "assistant", "model": "invented-model", "content": list(blocks)},
    } | extra


def text(value):
    return {"type": "text", "text": value}


def form(tool_id="toolu_1"):
    return {"type": "tool_use", "id": tool_id, "name": "AskUserQuestion", "input": ASK}


def reply(uuid, value, timestamp="2031-01-02T03:04:06.000Z"):
    return {
        "type": "user",
        "uuid": uuid,
        "sessionId": SESSION,
        "timestamp": timestamp,
        "message": {"role": "user", "content": value},
        "origin": {"kind": "human"},
        "promptSource": "typed",
    }


class Walker(unittest.TestCase):
    def walk(self, *records):
        result, log = Extraction(), QuestionLog()
        walker = claude_code.ClaudeCodeRecord(result, log)
        judged = [walker.feed(record) for record in records]
        return walker, result, log, judged

    def test_one_record_feeds_both_readers_through_one_state(self):
        record = assistant("a-1", text("I read this as [A-1 v1]."), form())
        walker, _, log, judged = self.walk(record)

        self.assertIsNone(judged[0])
        state = walker.state()
        self.assertEqual(state["asked"], {"toolu_1": "AskUserQuestion"})
        self.assertEqual(state["held"][0]["items"][0]["kind"], "restatement")
        self.assertTrue(state["seen"])
        self.assertEqual(log.questions, [])  # the form call has no result yet
        walker.finish()
        self.assertEqual([q.kind for q in log.questions], ["restatement", "question"])

    def test_a_record_judged_before_with_the_same_content_is_left_out(self):
        record = assistant("a-1", text("Shall I ship it?"))
        walker, _, log, judged = self.walk(record, record, record)
        walker.finish()

        self.assertEqual(judged, [None, True, True])
        self.assertEqual([q.text for q in log.questions], ["Shall I ship it?"])

    def test_a_record_judged_before_with_other_content_stops_the_walk(self):
        walker, _, _, _ = self.walk(assistant("a-1", text("Shall I ship it?")))
        with self.assertRaises(UnknownFormat):
            walker.feed(assistant("a-1", text("Shall I hold it?")))

    def test_a_repeated_user_record_with_other_content_stops_the_walk(self):
        walker, _, _, _ = self.walk(reply("u-1", "First."))
        with self.assertRaises(UnknownFormat):
            walker.feed(reply("u-1", "Second."))

    def test_a_state_passed_in_is_not_changed_by_feeding(self):
        record = assistant("a-1", form())
        result, log = Extraction(), QuestionLog()
        first = claude_code.ClaudeCodeRecord(result, log)
        first.feed(record)
        kept = json.loads(json.dumps(first.state()))
        claude_code.ClaudeCodeRecord.from_state(Extraction(), QuestionLog(), kept).feed(
            reply("u-1", "Keep it.")
        )
        self.assertEqual(kept, first.state())

    def test_read_claude_code_questions_uses_the_walker(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            path.write_text(json.dumps(assistant("a-1", form())) + "\n", encoding="utf-8")
            log = read_claude_code_questions(path)
        self.assertEqual([q.text for q in log.questions], ["Keep it?"])


class OldCursor(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "session.jsonl"

    def write(self, *rows):
        self.path.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
            encoding="utf-8",
        )

    def old_cursor(self, rows, end):
        line = json.dumps(rows[end - 1], ensure_ascii=False) + "\n"
        offset = len("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows[:end]))
        return Cursor.from_dict(
            {
                "offset": offset,
                "last_length": len(line),
                "last_sha256": hashlib.sha256(line.encode("utf-8")).hexdigest(),
                "words": {"asked": {}, "asked_questions": {}, "offered": None, "seen": {"x": "y"}},
                "questions": {"held": [], "seen": {"z": "w"}},
                "stored": [0, 0, ""],
                "replay": "",
                "progress": 0,
            }
        )

    def test_a_cursor_in_the_old_shape_is_rebuilt_without_returning_stored_rows(self):
        rows = [reply("u-1", "First."), assistant("a-1", form()), reply("u-2", "Keep it.")]
        self.write(*rows)
        cursor = self.old_cursor(rows, 2)

        found = read_claude_code(self.path, cursor)

        self.assertEqual([m.text for m in found.messages], ["Keep it."])
        self.assertEqual([q.text for q in found.questions], ["Keep it?"])
        self.assertTrue(found.cursor.state["seen"])
        self.assertEqual(found.cursor.state["asked"], {"toolu_1": "AskUserQuestion"})
        self.assertNotIn("words", found.cursor.as_dict())
        self.assertNotIn("questions", found.cursor.as_dict())

    def test_a_new_cursor_carries_only_one_state(self):
        rows = [reply("u-1", "First.")]
        self.write(*rows)
        found = read_claude_code(self.path)
        kept = found.cursor.as_dict()
        self.assertIn("state", kept)
        self.assertIn("seen", kept["state"])
