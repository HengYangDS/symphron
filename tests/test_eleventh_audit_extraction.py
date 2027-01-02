"""Eleventh audit: extraction fixes — Codex ids that are not strings, and a chat whose latest
session states no id."""

import json
import tempfile
import unittest
from pathlib import Path

from codex_records import completed, meta, stated, turn
from hermes_store import session, store

from symphron.extraction import UnknownFormat, extract_codex, hermes_chats, read_codex


class CodexIds(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "rollout.jsonl"

    def write(self, records):
        flat = [r for group in records for r in (group if isinstance(group, list) else [group])]
        with open(self.path, "a", encoding="utf-8") as log:
            log.write("".join(json.dumps(r) + "\n" for r in flat))

    def test_a_numeric_turn_id_stops_both_reads(self):
        self.write(
            [
                meta(),
                turn("composer", 1),
                stated("One.", "m-1", 1),
                completed("One.", "i-1", 1),
                stated("Two.", "m-2", 1),
            ]
        )
        with self.assertRaises(UnknownFormat) as raised:
            extract_codex(self.path)
        self.assertIn("task_started", str(raised.exception))
        with self.assertRaises(UnknownFormat):
            read_codex(self.path)

    def test_a_numeric_message_id_stops_both_reads(self):
        self.write(
            [
                meta(),
                turn("composer"),
                stated("Hi.", 5, kinds=("agents_md.instructions",)),
                stated("Two.", "m-2"),
            ]
        )
        with self.assertRaises(UnknownFormat) as raised:
            extract_codex(self.path)
        self.assertIn("5", str(raised.exception))
        with self.assertRaises(UnknownFormat):
            read_codex(self.path)

    def test_an_empty_completed_turn_id_stops_both_reads(self):
        self.write([meta(), turn("composer"), stated("One.", "m-1"), completed("One.", "i-1", "")])
        with self.assertRaises(UnknownFormat) as raised:
            extract_codex(self.path)
        self.assertIn("i-1", str(raised.exception))
        with self.assertRaises(UnknownFormat):
            read_codex(self.path)

    def test_a_numeric_completed_item_id_stops_both_reads(self):
        self.write([meta(), turn("composer"), stated("One.", "m-1"), completed("One.", 7)])
        with self.assertRaises(UnknownFormat) as raised:
            extract_codex(self.path)
        self.assertIn("7", str(raised.exception))
        with self.assertRaises(UnknownFormat):
            read_codex(self.path)


class HermesLatestSessionWithoutIds(unittest.TestCase):
    def test_a_latest_copy_whose_session_states_no_id_is_not_own(self):
        with tempfile.TemporaryDirectory() as folder:
            path = store(
                folder,
                [
                    session(
                        "weixin",
                        "sess-root",
                        chat_type="dm",
                        chat_id="peer-1",
                        user_id="peer-1",
                    ),
                    session(
                        "desktop",
                        "sess-branch",
                        model_config=json.dumps({"_branched_from": "sess-root"}),
                    ),
                ],
                [
                    {"content": "Keep it.", "session_id": "sess-root", "message_uid": "uid-a"},
                    {"content": "Keep it.", "session_id": "sess-branch", "message_uid": "uid-a"},
                ],
            )
            self.assertEqual(hermes_chats(path), [("weixin:peer-1", 1, False)])
