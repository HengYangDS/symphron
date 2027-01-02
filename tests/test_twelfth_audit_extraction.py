"""Twelfth audit: extraction and delivery fixes — a side-chain user record closes the offered
buttons, a replaced Hermes store resets the place, a clarify row with two equal questions keeps
extracting, a taken-back control answer is not standing, and an expired replay counts from its
progress."""

import hashlib
import json
import tempfile
import time
import unittest
from pathlib import Path

import test_extract_claude_code as claude_code
from hermes_store import SESSION, clarify, response, session, store
from test_eighth_audit_extraction import WRAP, assistant
from test_hook import SESSION as HOOK_SESSION
from test_hook import HookCase

import symphron.delivery.session_state as session_state
import symphron.delivery.sources as delivery_sources
from symphron.extraction import Cursor, incremental, read_hermes


class SidechainOffer(unittest.TestCase):
    def test_a_sidechain_user_record_closes_the_offered_buttons(self):
        offer = assistant("a-1", [WRAP])
        side = claude_code.user("Research the parser.", "u-sub", isSidechain=True)
        result = claude_code.run_on([offer, side, claude_code.user("Yes", "u-1")])
        self.assertEqual([m.source for m in result.messages], ["pending"])
        self.assertIsNone(result.messages[0].control)


class HermesPlace(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def test_a_replaced_store_resets_the_place(self):
        path = store(self.folder.name, [session()], [{"content": "One."}])
        first = read_hermes(path, SESSION)
        self.assertEqual([m.text for m in first.messages], ["One."])
        Path(path).unlink()
        store(self.folder.name, [session()], [{"content": "Two.", "message_uid": "other-1"}])
        second = read_hermes(path, SESSION, first.place)
        self.assertEqual([m.text for m in second.messages], ["Two."])


class HermesClarify(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def test_a_taken_back_control_answer_is_not_standing(self):
        rows = [
            {
                "role": "tool",
                "tool_name": "clarify",
                "content": clarify(response("Ship?", "answered", "Yes.")),
                "message_uid": "uid-q1",
                "active": 0,
                "compacted": 0,
            }
        ]
        path = store(self.folder.name, [session()], rows)
        result = read_hermes(path, SESSION)
        self.assertEqual(len(result.messages), 1)
        self.assertIn("taken back", result.messages[0].evidence)


class ReplayBehind(HookCase):
    def test_an_expired_replaying_cursor_counts_from_its_progress(self):
        record = {"ledgers": self.ledgers, "sessions": [HOOK_SESSION]}
        source = delivery_sources.ClaudeCodeSource(self.transcript, frozenset())
        size = self.transcript.stat().st_size
        last = self.transcript.read_bytes().splitlines(keepends=True)[-1]
        cursor = Cursor(
            offset=size,
            last_length=len(last),
            last_sha256=hashlib.sha256(last).hexdigest(),
            replay=True,
            progress=5,
        )
        session_state.write_json(
            self.ledgers.cursor(self.transcript),
            {"path": str(self.transcript)} | cursor.as_dict(),
        )
        result = source.update(record, HOOK_SESSION, time.monotonic() - 1)
        self.assertEqual(result["behind"], size - 5)


class SeenCompanion(HookCase):
    def test_the_seen_marks_live_in_a_companion_file(self):
        record = {"ledgers": self.ledgers, "sessions": [HOOK_SESSION]}
        source = delivery_sources.ClaudeCodeSource(self.transcript, frozenset())
        first = source.update(record, HOOK_SESSION, time.monotonic() + 30)
        self.assertEqual(first["behind"], 0)
        cursor = json.loads(self.ledgers.cursor(self.transcript).read_text(encoding="utf-8"))
        self.assertIs(cursor["state"]["seen"], True)
        seen = self.ledgers.cursor(self.transcript).with_suffix(".seen")
        lines = seen.read_text(encoding="utf-8").splitlines()
        self.assertTrue(lines)
        source.update(record, HOOK_SESSION, time.monotonic() + 30)
        self.assertEqual(seen.read_text(encoding="utf-8").splitlines(), lines)
        self.assertEqual(len(self.ledgers.words.read_text(encoding="utf-8").splitlines()), 1)

    def test_a_truncated_mark_is_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "x.seen"
            path.write_text("abc123 abcd\n" + "0" * 16 + " " + "a" * 64 + "\n", encoding="utf-8")
            self.assertEqual(list(incremental.read_seen(path)), ["0" * 16])


class ReplacedReplay(HookCase):
    def test_a_replaced_record_does_not_use_the_old_progress(self):
        record = {"ledgers": self.ledgers, "sessions": [HOOK_SESSION]}
        source = delivery_sources.ClaudeCodeSource(self.transcript, frozenset())
        size = self.transcript.stat().st_size
        cursor = Cursor(offset=size, last_length=1, last_sha256="bad", replay=True, progress=5)
        session_state.write_json(
            self.ledgers.cursor(self.transcript),
            {"path": str(self.transcript)} | cursor.as_dict(),
        )
        result = source.update(record, HOOK_SESSION, time.monotonic() - 1)
        self.assertEqual(result["behind"], size)
