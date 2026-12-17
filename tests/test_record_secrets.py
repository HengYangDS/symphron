"""Secrets a store scans with the packaged scanner, and redactions stored once, on temporary
folders and invented messages."""

import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_record as record_tests

from symphron.extraction import QuestionLog, Shown, store_questions
from symphron.record import entries, store_words

TOKEN = record_tests.TOKEN
message = record_tests.message


class Secrets(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "words.jsonl"

    def tearDown(self):
        self.folder.cleanup()

    def test_a_question_holding_a_secret_is_stored_redacted_with_its_text(self):
        store_words(
            self.path,
            [
                message(
                    "yes",
                    record="rec-q",
                    control="wrap_up",
                    question=f"is this your token {TOKEN}?",
                )
            ],
        )
        entry = next(entries(self.path))
        self.assertNotIn(TOKEN, entry["question"])
        self.assertIn("github-pat", entry["question"])
        self.assertEqual((entry["text"], entry["redacted"]), ("yes", 1))

    def test_a_secret_found_in_one_batch_is_redacted_in_the_next(self):

        from symphron.record import record

        secret = "Zq8v9Xk2Lm4Np6Qr8St0"
        batch = [
            message(f'api_key = "{secret}"', record="rec-1"),
            message(f"I rotated {secret} today", record="rec-2"),
        ]
        rules = record._redaction() | {"batch_texts": 1}
        with mock.patch.object(record, "_redaction", return_value=rules):
            store_words(self.path, batch)
        stored = {entry["message_id"]: entry for entry in entries(self.path)}
        self.assertNotIn(secret, stored["rec-1"]["text"])
        self.assertNotIn(secret, stored["rec-2"]["text"])
        self.assertEqual((stored["rec-1"]["redacted"], stored["rec-2"]["redacted"]), (1, 1))

    def test_a_redacted_message_stored_again_without_its_neighbour_is_present(self):

        from symphron.record import record

        secret = "Zq8v9Xk2Lm4Np6Qr8St0"
        batch = [
            message(f'api_key = "{secret}"', record="rec-1"),
            message(f"I rotated {secret} today", record="rec-2"),
        ]
        rules = record._redaction() | {"batch_texts": 1}
        with mock.patch.object(record, "_redaction", return_value=rules):
            store_words(self.path, batch)
        with mock.patch.object(record, "redact_texts", side_effect=AssertionError("scanned")):
            self.assertEqual(store_words(self.path, batch[1:]), (0, 1))

    def test_a_directory_and_environment_cannot_hide_a_secret(self):
        from unittest import mock

        allowlist = "[extend]\nuseDefault = true\n\n[allowlist]\nregexes = ['ghp_']\n"
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder) / ".gitleaks.toml"
            config.write_text(allowlist, encoding="utf-8")
            (Path(folder) / ".gitleaksignore").write_text("stdin:github-pat:1\n", encoding="utf-8")
            here = os.getcwd()
            os.chdir(folder)
            try:
                with mock.patch.dict(os.environ, {"GITLEAKS_CONFIG": str(config)}):
                    store_words(
                        self.path,
                        [message(f"token {TOKEN} // gitleaks:allow", record="rec-1")],
                    )
            finally:
                os.chdir(here)
        entry = next(entries(self.path))
        self.assertNotIn(TOKEN, entry["text"])
        self.assertEqual(entry["redacted"], 1)

    def test_a_question_stored_redacted_is_not_scanned_again(self):

        question = Shown(
            agent="claude-code",
            session="sess-invented",
            message_id="rec-q",
            timestamp="2031-01-02T03:01:00.000Z",
            position=0,
            text=f"is this your token {TOKEN}?",
            sha256=hashlib.sha256(f"is this your token {TOKEN}?".encode()).hexdigest(),
            kind="question",
        )
        questions = Path(self.folder.name) / "questions.jsonl"
        store_questions(questions, QuestionLog(questions=[question]))
        with mock.patch("symphron.record.redact_texts", side_effect=AssertionError("scanned")):
            self.assertEqual(store_questions(questions, QuestionLog(questions=[question])), (0, 1))


if __name__ == "__main__":
    unittest.main()
