"""Regression tests for the sixth audit's extraction findings."""

import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hermes_store import SESSION as HERMES_SESSION
from hermes_store import STEER_CLOSE, STEER_OPEN, append, clarify, response, session, store
from test_extract_claude_code import user
from test_extraction_fourth_edges import reply
from test_questions import assistant, text, tool

import symphron.extraction.primitives as primitives
from symphron.extraction import (
    Cursor,
    UnknownFormat,
    extract_hermes,
    hermes_chats,
    read_claude_code,
    read_claude_code_questions,
    read_hermes,
    turn_ended,
)
from symphron.extraction import extraction as extraction_module

TAIL_BYTES = extraction_module.TAIL_BYTES


class HermesOldPlace(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def test_an_old_place_without_said_keeps_the_uids_it_returned(self):
        path = store(
            self.folder,
            [session()],
            [{"content": "Rename the module.", "message_uid": "uid-a"}],
        )
        first = read_hermes(path, HERMES_SESSION)
        old = {"through": first.place["through"]}
        second = read_hermes(path, HERMES_SESSION, old)
        self.assertEqual(second.messages, [])
        self.assertIn("uid-a", second.place["said"])
        append(path, [{"content": "Rename the module.", "message_uid": "uid-a", "active": 1}])
        third = read_hermes(path, HERMES_SESSION, second.place)
        self.assertEqual(third.messages, [])


class ClaudeCodeApprovalMarker(unittest.TestCase):
    def test_a_prose_approval_marker_stays_with_its_question(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            path.write_text(
                json.dumps(assistant("a-1", text("Delete the old branches? [A:D-1 v2]"))) + "\n",
                encoding="utf-8",
            )
            log = read_claude_code_questions(path)
        self.assertEqual(
            [(q.kind, q.text, q.entry, q.version) for q in log.questions],
            [("question", "Delete the old branches? [A:D-1 v2]", None, None)],
        )


class HermesIncrementalCounts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def reasons(self, path, session_id, place=None):
        found = []
        real = primitives.leave_out

        def record(result, reason):
            found.append(reason)
            real(result, reason)

        with mock.patch.object(primitives, "leave_out", record):
            read = read_hermes(path, session_id, place)
        return read, found

    def test_an_incremental_read_counts_a_branch_copy(self):
        child = session(
            "desktop", "sess-child", model_config=json.dumps({"_branched_from": HERMES_SESSION})
        )
        row = {"content": "Keep the public API unchanged.", "message_uid": "uid-h"}
        path = store(
            self.folder,
            [session(), child],
            [row, row | {"session_id": "sess-child"}],
        )
        read, reasons = self.reasons(path, "sess-child")
        self.assertEqual(read.messages, [])
        self.assertEqual(reasons.count("a copy in a branch session"), 1)

    def test_an_incremental_read_does_not_count_an_old_rows_left_out_again(self):
        path = store(
            self.folder,
            [session()],
            [{"content": "Rename the module.", "message_uid": "uid-a"}],
        )
        first = read_hermes(path, HERMES_SESSION)
        self.assertEqual([m.text for m in first.messages], ["Rename the module."])
        db = sqlite3.connect(path)
        try:
            db.execute("UPDATE messages SET observed = 1, active = 0")
            db.commit()
        finally:
            db.close()
        append(path, [{"content": "Rename the module.", "message_uid": "uid-a", "active": 1}])
        second, reasons = self.reasons(path, HERMES_SESSION, first.place)
        self.assertEqual(second.messages, [])
        self.assertNotIn("observed only", reasons)
        self.assertEqual(reasons.count("another stored copy of the same message"), 1)


class HermesControlKind(unittest.TestCase):
    def test_a_control_row_with_an_unknown_display_kind_stops_the_run(self):
        with tempfile.TemporaryDirectory() as folder:
            path = store(
                folder,
                [session()],
                [
                    {
                        "role": "tool",
                        "tool_name": "clarify",
                        "content": clarify(response("Ship it?", "answered", "Yes.")),
                        "display_kind": "hologram",
                    }
                ],
            )
            with self.assertRaises(UnknownFormat) as raised:
                extract_hermes(path)
        self.assertIn("hologram", str(raised.exception))


class HermesChatCounts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def chat_session(self, number="1", **more):
        peer = f"peer-{number}"
        return session(source="weixin", chat_type="dm", chat_id=peer, user_id=peer, **more)

    def test_rows_extraction_leaves_out_are_not_counted(self):
        rows = [
            {"content": ""},
            {"content": "Real."},
            {"content": "Overheard.", "observed": 1},
            {"content": "[a notice]", "display_kind": "hidden"},
        ]
        path = store(self.folder, [self.chat_session()], rows)
        self.assertEqual(hermes_chats(path), [("weixin:peer-1", 1, True)])

    def test_a_delegate_session_is_not_counted(self):
        delegated = self.chat_session(model_config=json.dumps({"_delegate_from": "sess-parent"}))
        path = store(self.folder, [delegated], [{"content": "Delegated."}])
        self.assertEqual(hermes_chats(path), [])

    def test_null_flags_are_counted_as_extraction_counts_them(self):
        path = store(
            self.folder,
            [self.chat_session()],
            [{"content": "Typed.", "observed": None, "_compressed_summary": None}],
        )
        self.assertEqual(hermes_chats(path), [("weixin:peer-1", 1, True)])

    def test_a_store_missing_a_message_column_stops_the_read(self):
        path = store(
            self.folder,
            [self.chat_session()],
            [{"content": "Typed."}],
            drop_column="observed",
        )
        with self.assertRaises(UnknownFormat):
            hermes_chats(path)

    def test_the_user_role_comes_from_the_criteria(self):
        changed = dict(primitives.criteria("hermes")) | {"user_role": "person"}
        path = store(self.folder, [self.chat_session()], [{"role": "person", "content": "Typed."}])
        with mock.patch.object(primitives, "criteria", return_value=changed):
            self.assertEqual(hermes_chats(path), [("weixin:peer-1", 1, True)])


class ClaudeCodeButtons(unittest.TestCase):
    def test_buttons_with_actions_and_no_question_show_nothing_and_offer_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            call = assistant("a-1", tool("mcp__ccd_turn__wrap_up", {"actions": [{"label": "Yes"}]}))
            typed = user("Yes", "u-1", origin={"kind": "human"})
            path.write_text(json.dumps(call) + "\n" + json.dumps(typed) + "\n", encoding="utf-8")
            self.assertEqual(read_claude_code_questions(path).questions, [])
            read = read_claude_code(path)
        self.assertEqual(
            [(m.message_id, m.source, m.control) for m in read.messages],
            [("u-1", "own", None)],
        )

    def test_a_later_actions_call_with_no_ask_withdraws_an_earlier_offer(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            asked = assistant(
                "a-1",
                tool(
                    "mcp__ccd_turn__wrap_up",
                    {"ask": "Pick one", "actions": [{"label": "Yes"}]},
                    tool_id="toolu_1",
                ),
            )
            withdrawn = assistant(
                "a-2",
                tool(
                    "mcp__ccd_turn__wrap_up",
                    {"actions": [{"label": "Yes"}]},
                    tool_id="toolu_2",
                ),
            )
            typed = user("Yes", "u-1", origin={"kind": "human"})
            path.write_text(
                "\n".join(json.dumps(record) for record in (asked, withdrawn, typed)) + "\n",
                encoding="utf-8",
            )
            read = read_claude_code(path)
        self.assertEqual(
            [(m.message_id, m.source, m.control) for m in read.messages],
            [("u-1", "own", None)],
        )

    def test_buttons_with_a_question_that_is_not_text_stop_the_run(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            record = assistant(
                "a-1", tool("mcp__ccd_turn__wrap_up", {"ask": 0, "actions": [{"label": "Yes"}]})
            )
            path.write_text(json.dumps(record) + "\n", encoding="utf-8")
            with self.assertRaises(UnknownFormat) as raised:
                read_claude_code_questions(path)
        self.assertIn("mcp__ccd_turn__wrap_up", str(raised.exception))


class HermesSteerWrapper(unittest.TestCase):
    def test_a_wrapper_with_no_text_between_stops_the_run(self):
        with tempfile.TemporaryDirectory() as folder:
            path = store(
                folder,
                [session()],
                [{"content": f"{STEER_OPEN}\n{STEER_CLOSE}", "display_kind": "steer"}],
            )
            with self.assertRaises(UnknownFormat):
                extract_hermes(path)

    def test_an_archived_copy_with_only_the_opening_wrapper_stops_the_run(self):
        for content in (STEER_OPEN, STEER_OPEN + "\n"):
            with self.subTest(content=content), tempfile.TemporaryDirectory() as folder:
                path = store(folder, [session()], [{"content": content}])
                with self.assertRaises(UnknownFormat):
                    extract_hermes(path)


class TurnEndedTail(unittest.TestCase):
    MARK = {
        "type": "system",
        "subtype": "stop_hook_summary",
        "timestamp": "2031-01-02T03:04:05Z",
    }

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "session.jsonl"

    def test_a_mark_before_the_tail_is_unknown(self):
        pad = "x" * (TAIL_BYTES - 1) + "\n"
        self.path.write_text(json.dumps(self.MARK) + "\n" + pad, encoding="utf-8")
        self.assertIsNone(turn_ended("claude-code", self.path, "2031-01-02T01:00:00Z"))

    def test_a_final_line_longer_than_the_tail_is_unknown(self):
        line = json.dumps(self.MARK | {"pad": "x" * TAIL_BYTES}) + "\n"
        self.path.write_text(line, encoding="utf-8")
        self.assertIsNone(turn_ended("claude-code", self.path, "2031-01-02T01:00:00Z"))


class IncrementalReplay(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "session.jsonl"

    def test_an_unreadable_line_in_the_replay_is_counted(self):
        line1 = json.dumps(reply("u-1", "First."), ensure_ascii=False) + "\n"
        line2 = json.dumps(reply("u-2", "Second."), ensure_ascii=False) + "\n"
        bad = b"not json\n"
        self.path.write_bytes(bad + line1.encode() + line2.encode())
        cursor = Cursor(
            len(bad) + len(line1.encode()),
            len(line1),
            hashlib.sha256(line1.encode()).hexdigest(),
        )
        found = read_claude_code(self.path, cursor)
        self.assertEqual(found.unreadable_lines, 1)
        self.assertEqual([m.text for m in found.messages], ["Second."])

    def test_remaining_counts_the_bytes_left_while_the_replay_is_unfinished(self):
        line1 = json.dumps(reply("u-1", "First."), ensure_ascii=False) + "\n"
        line2 = json.dumps(reply("u-2", "Second."), ensure_ascii=False) + "\n"
        self.path.write_text(line1 + line2, encoding="utf-8")
        data = (line1 + line2).encode()
        cursor = Cursor(len(data), len(line2), hashlib.sha256(line2.encode()).hexdigest())
        with mock.patch("symphron.extraction.incremental.time.monotonic", return_value=2.0):
            found = read_claude_code(self.path, cursor, deadline=1.0)
        self.assertFalse(found.reached_end)
        self.assertEqual(found.remaining, len(line2.encode()))


if __name__ == "__main__":
    unittest.main()
