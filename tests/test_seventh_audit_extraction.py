"""Extraction cases from the seventh audit, 2026-12-29; on invented records and stores only."""

import json
import tempfile
import unittest
from pathlib import Path

from codex_records import CodexCase, completed, meta, stated, turn
from hermes_store import SESSION, clarify, response, session, store

from symphron.extraction import (
    UnknownFormat,
    claude_code_text,
    extract_hermes,
    hermes_chats,
    read_codex,
)


class CodexOrder(CodexCase):
    def test_completed_items_out_of_order_across_reads_pair_by_text(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rollout.jsonl"

            def write(records):
                with open(path, "a", encoding="utf-8") as log:
                    for record in records:
                        log.write(json.dumps(record, ensure_ascii=False) + "\n")

            write([meta(), turn("composer"), stated("One.", "m-1"), stated("Two.", "m-2")])
            first = read_codex(path)
            self.assertEqual([m.text for m in first.messages], ["One.", "Two."])
            write([completed("Two.", "i-2"), completed("One.", "i-1")])
            second = read_codex(path, first.place)
            self.assertEqual(second.messages, [])

    def test_a_fork_parent_that_is_not_a_thread_id_is_refused(self):
        self.stops([meta(forked_from_id=7), turn("composer")], "fork parent")


class SentBefore(unittest.TestCase):
    def test_an_equal_timestamp_is_not_shown_to_follow_the_offer(self):
        stamp = "2031-01-02T03:04:05.000Z"
        self.assertTrue(claude_code_text.sent_before(stamp, stamp))
        self.assertFalse(claude_code_text.sent_before("2031-01-02T03:04:06.000Z", stamp))


class HermesBranchStanding(unittest.TestCase):
    def test_a_live_copy_in_a_branch_keeps_the_message_from_being_taken_back(self):
        child = session(
            "desktop", "sess-child", model_config=json.dumps({"_branched_from": SESSION})
        )
        rows = [
            {"content": "Keep it.", "message_uid": "uid-a", "active": 0, "compacted": 0},
            {
                "content": "Keep it.",
                "message_uid": "uid-a",
                "session_id": "sess-child",
                "active": 1,
            },
        ]
        with tempfile.TemporaryDirectory() as folder:
            result = extract_hermes(store(folder, [session(), child], rows))
        self.assertEqual([m.text for m in result.messages], ["Keep it."])
        self.assertNotIn("taken back", result.messages[0].evidence)


class HermesChatsSharing(unittest.TestCase):
    def chat(self, number="1", **more):
        peer = f"peer-{number}"
        stated_row = {"source": "weixin", "chat_type": "dm", "chat_id": peer, "user_id": peer}
        return session(**(stated_row | more))

    def test_two_session_rows_with_one_id_are_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            path = store(
                folder,
                [self.chat(), self.chat()],
                [{"content": "Hello.", "session_id": SESSION}],
                session_key="",
            )
            with self.assertRaises(UnknownFormat) as raised:
                hermes_chats(path)
            self.assertIn("two session rows share the id", str(raised.exception))

    def test_a_clarify_answer_counts_as_a_message_of_the_chat(self):
        with tempfile.TemporaryDirectory() as folder:
            rows = [
                {
                    "role": "tool",
                    "tool_name": "clarify",
                    "content": clarify(response("Ship the importer?", "answered", "Yes.")),
                    "message_uid": "uid-q1",
                }
            ]
            path = store(folder, [self.chat()], rows)
            self.assertEqual(hermes_chats(path), [("weixin:peer-1", 1, True)])


if __name__ == "__main__":
    unittest.main()
