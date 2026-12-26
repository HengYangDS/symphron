"""Regression tests for the fifth audit's extraction findings."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import test_extract_claude_code as claude_code
from test_extraction_review_edges import asked, reply

from symphron.extraction import Cursor, UnknownFormat, read_claude_code


class ClaudeCodeShapes(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "session.jsonl"

    def write(self, *rows):
        self.path.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
            encoding="utf-8",
        )

    def test_one_key_with_two_texts_stops_the_read(self):
        self.write(reply("u-1", "First."), reply("u-1", "Other."))
        with self.assertRaises(UnknownFormat):
            read_claude_code(self.path)

    def test_a_user_record_whose_message_role_is_not_user_stops_the_read(self):
        record = reply("u-1", "Not the person's.")
        record["message"]["role"] = "assistant"
        self.write(record)
        with self.assertRaises(UnknownFormat):
            read_claude_code(self.path)

    def test_a_relayed_record_without_a_sender_stops_the_read(self):
        record = claude_code.user("Relayed.", "u-1", origin={"kind": "peer"}, promptSource="typed")
        self.write(record)
        with self.assertRaises(UnknownFormat):
            read_claude_code(self.path)

    def test_a_form_answer_about_an_unasked_question_is_left_out(self):
        result = {
            "type": "user",
            "uuid": "u-2",
            "sessionId": claude_code.SESSION,
            "timestamp": "2031-01-02T03:04:06.000Z",
            "message": {
                "role": "user",
                "content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "x"}],
            },
            "toolUseResult": {"answers": {"Q2": "x"}},
            "origin": {"kind": "human"},
            "promptSource": "typed",
        }
        self.write(asked(), result)
        found = read_claude_code(self.path)
        self.assertEqual([m.text for m in found.messages], [])

    def test_a_deadline_at_the_end_of_a_complete_file_still_reaches_the_end(self):
        self.write(reply("u-1", "First."))
        found = read_claude_code(self.path, deadline=0.0)
        self.assertTrue(found.reached_end)
        self.assertEqual(found.remaining, 0)

    def test_a_finished_replay_is_not_skipped_by_the_unchanged_fast_path(self):
        self.write(reply("u-1", "First."), reply("u-2", "Second."))
        line = json.dumps(reply("u-1", "First."), ensure_ascii=False) + "\n"
        end = len(line.encode("utf-8"))
        cursor = Cursor(
            offset=end,
            last_length=len(line),
            last_sha256=hashlib.sha256(line.encode("utf-8")).hexdigest(),
            words={},
            questions={},
        )
        found = read_claude_code(self.path, cursor)
        self.assertEqual([m.text for m in found.messages], ["Second."])


if __name__ == "__main__":
    unittest.main()
