"""Eighth audit: extraction fixes — sidechain user records, a Codex injected message before a
copied record, orphan Hermes rows, Hermes timestamps on left-out rows, and the chat own flag."""

import json
import tempfile
import unittest

import test_extract_claude_code as claude_code
from codex_records import PARENT, CodexCase, copied, meta, stated, turn
from hermes_store import session, store

from symphron.extraction import UnknownFormat, extract_hermes, hermes_chats, read_hermes

WRAP = {
    "type": "tool_use",
    "id": "toolu_1",
    "name": "mcp__ccd_turn__wrap_up",
    "input": {
        "recap": "Done.",
        "ask": "Delete?",
        "actions": [{"label": "Yes"}, {"label": "No"}],
    },
}


def assistant(uuid, blocks, **extra):
    return {
        "type": "assistant",
        "uuid": uuid,
        "sessionId": claude_code.SESSION,
        "timestamp": "2031-01-02T03:04:05.000Z",
        "message": {"role": "assistant", "model": "invented-model", "content": blocks},
        **extra,
    }


class SidechainUser(unittest.TestCase):
    def test_a_sidechain_user_record_is_not_the_persons_message(self):
        record = claude_code.user("Research the parser.", "u-sub", isSidechain=True)
        result = claude_code.run_on([record])
        self.assertEqual(result.messages, [])
        self.assertTrue(result.left_out)

    def test_a_sidechain_user_record_cannot_finish_a_held_question(self):
        records = [
            assistant("a-1", [WRAP]),
            claude_code.user("Yes", "u-1", isSidechain=True),
        ]
        result = claude_code.run_on(records)
        self.assertEqual(result.messages, [])


class InjectedBeforeCopied(CodexCase):
    def test_an_injected_message_before_a_copied_record_stops_the_run(self):
        records = [
            meta(forked_from_id=PARENT),
            turn("composer", "t-0"),
            stated(
                "Run it.",
                "m-80",
                "t-0",
                kinds=("additional_content.automation_run",),
            ),
            copied(stated("Said there.", "m-81", "t-0")),
        ]
        self.stops(records, "m-80")


class OrphanHermesRows(unittest.TestCase):
    def test_a_read_of_a_missing_session_with_its_rows_stops(self):
        with tempfile.TemporaryDirectory() as folder:
            path = store(
                folder,
                [session()],
                [{"content": "From nobody.", "session_id": "missing"}],
            )
            with self.assertRaises(UnknownFormat) as raised:
                read_hermes(path, "missing")
            self.assertIn("missing", str(raised.exception))

    def test_a_missing_session_with_no_rows_reads_empty(self):
        with tempfile.TemporaryDirectory() as folder:
            path = store(folder, [session()], [{"content": "Hi."}])
            read = read_hermes(path, "missing")
            self.assertEqual(read.messages, [])


class LeftOutTimestamp(unittest.TestCase):
    def test_a_hidden_user_row_with_no_time_stops(self):
        args = (
            [session()],
            [{"content": "Hidden.", "display_kind": "hidden", "timestamp": None}],
        )
        with self.assertRaises(UnknownFormat):
            extract_hermes(store(tempfile.mkdtemp(), *args))


class ChatOwnFromLatestCopy(unittest.TestCase):
    def test_own_flag_comes_from_the_latest_copy_session(self):
        root = session("weixin", "sess-root", chat_type="dm", chat_id="peer-1", user_id="other")
        branch = session(
            "weixin",
            "sess-branch",
            model_config=json.dumps({"_branched_from": "sess-root"}),
            chat_type="dm",
            chat_id="peer-1",
            user_id="peer-1",
        )
        rows = [
            {"content": "Keep it.", "message_uid": "uid-a", "session_id": "sess-root"},
            {
                "content": "Keep it.",
                "message_uid": "uid-a",
                "session_id": "sess-branch",
            },
        ]
        with tempfile.TemporaryDirectory() as folder:
            path = store(folder, [root, branch], rows)
            result = extract_hermes(path)
            self.assertEqual(len(result.messages), 1)
            chats = hermes_chats(path)
        self.assertEqual(chats, [("weixin:peer-1", 1, True)])


if __name__ == "__main__":
    unittest.main()
