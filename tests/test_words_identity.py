"""The identity of a stored message across reads: evidence is not part of it, and a Codex
message stored under its completed item's id is the same message when it comes back under its
own record's id; on invented ledgers only."""

import tempfile
import unittest
from pathlib import Path

from test_record import message

from symphron.record import store_words, verify


class MessageIdentity(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "words.jsonl"

    def test_a_message_stored_again_with_other_evidence_is_the_same_message(self):
        self.assertEqual(store_words(self.path, [message(record="rec-1")]), (1, 0))

        again = message(record="rec-1", evidence="turn_trigger=other")
        self.assertEqual(store_words(self.path, [again]), (0, 1))
        self.assertEqual(verify(self.path), 1)

    def test_a_codex_message_stored_under_its_completed_items_id_is_the_same_message(self):
        evidence = "turn_trigger=composer (declared by the client); thread source=vscode"
        kept = message(
            record="i-15",
            agent="codex",
            timestamp="2031-01-02T03:04:03.000Z",
            evidence=evidence,
        )
        self.assertEqual(store_words(self.path, [kept]), (1, 0))

        again = message(
            record="m-15",
            agent="codex",
            timestamp="2031-01-02T03:04:02.500Z",
            completed_id="i-15",
            evidence=evidence,
        )
        self.assertEqual(store_words(self.path, [again]), (0, 1))
        self.assertEqual(verify(self.path), 1)

    def test_a_codex_control_reply_stored_under_its_completed_items_id_is_the_same_message(self):
        evidence = "question control=request_user_input_async; turn_trigger=composer"
        fields = dict(
            source="control",
            control="request_user_input_async",
            question="Update all ten?",
            index=0,
            agent="codex",
            evidence=evidence,
        )
        kept = message(
            "One at a time.", record="i-51", timestamp="2031-01-02T03:04:03.000Z", **fields
        )
        self.assertEqual(store_words(self.path, [kept]), (1, 0))

        again = message(
            "One at a time.",
            record="m-i-51",
            timestamp="2031-01-02T03:04:02.500Z",
            completed_id="i-51",
            **fields,
        )
        self.assertEqual(store_words(self.path, [again]), (0, 1))
        self.assertEqual(verify(self.path), 1)


if __name__ == "__main__":
    unittest.main()
