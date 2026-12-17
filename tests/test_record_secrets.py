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

    def test_two_form_answers_whose_questions_redact_alike_are_both_stored(self):

        from symphron.record import record

        other = "ghp_" + "Zy3kQ7mN2pL9vR4tW8zB1cD5fG6hJ0aS2dF4"
        answers = [
            message(
                answer,
                record="rec-form",
                source="control",
                control="AskUserQuestion",
                question=f"use {token}?",
                asked_in="call-1",
                index=index,
            )
            for index, (token, answer) in enumerate(zip((TOKEN, other), ("yes", "no"), strict=True))
        ]
        self.assertEqual(store_words(self.path, answers), (2, 0))
        stored = list(entries(self.path))
        self.assertEqual([(e["text"], e["index"]) for e in stored], [("yes", 0), ("no", 1)])
        self.assertEqual(stored[0]["question"], stored[1]["question"])
        self.assertNotIn(TOKEN, self.path.read_text(encoding="utf-8"))
        self.assertNotIn(other, self.path.read_text(encoding="utf-8"))
        with mock.patch.object(record, "redact_texts", side_effect=AssertionError("scanned")):
            self.assertEqual(store_words(self.path, answers), (0, 2))

    def test_a_stored_redaction_matches_any_text_at_its_marks(self):
        from symphron.record import redacted_matches

        self.assertTrue(redacted_matches("[已遮:github-pat]", "ghp_abc"))
        self.assertTrue(redacted_matches("a [已遮:github-pat] b", "a ghp_abc b"))
        self.assertTrue(redacted_matches("x[已遮:github-pat]", "x y"))
        self.assertTrue(redacted_matches("[已遮:a][已遮:b]", "xy"))
        self.assertFalse(redacted_matches("a [已遮:github-pat] b", "a ghp_abc c"))
        self.assertFalse(redacted_matches("a [已遮:github-pat] b", "a ghp_abc"))
        self.assertTrue(redacted_matches("plain", "plain"))
        self.assertFalse(redacted_matches("plain", "other"))

    def test_a_store_cut_at_its_deadline_stores_the_rest_on_a_reread(self):

        from symphron.record import Unfinished, record

        first, second = message("one", record="rec-1"), message("two", record="rec-2")
        real = record.redact_texts

        def cut(texts, deadline=None):
            return real(texts, deadline)[:1]

        with mock.patch.object(record, "redact_texts", side_effect=cut):
            with self.assertRaises(Unfinished):
                store_words(self.path, [first, second])
        self.assertEqual([entry["message_id"] for entry in entries(self.path)], ["rec-1"])
        scanned = []

        def recorded(texts, deadline=None):
            scanned.append(texts)
            return real(texts, deadline)

        with mock.patch.object(record, "redact_texts", side_effect=recorded):
            self.assertEqual(store_words(self.path, [first, second]), (1, 1))
        self.assertEqual(scanned, [["two"]])

    def test_a_rewritten_plain_codex_message_stops_before_scanning(self):

        from symphron.record import RewrittenWords, record

        store_words(self.path, [message("One.", record="rec-1", agent="codex")])
        with mock.patch.object(record, "redact_texts", side_effect=AssertionError("scanned")):
            with self.assertRaises(RewrittenWords):
                store_words(self.path, [message("Two.", record="rec-1", agent="codex")])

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


class StoreChecks(unittest.TestCase):
    """A store refuses an entry the state computation would refuse, before appending anything."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "words.jsonl"

    def tearDown(self):
        self.folder.cleanup()

    def test_a_message_whose_time_has_no_zone_is_refused_and_not_stored(self):
        from symphron.record import StateFault

        with self.assertRaises(StateFault) as raised:
            store_words(
                self.path, [message("hello", record="rec-1", timestamp="2031-01-02T03:04:05")]
            )
        self.assertIn("without a zone", str(raised.exception))
        self.assertFalse(self.path.exists())

    def test_a_message_with_no_source_is_refused_and_not_stored(self):
        from symphron.record import StateFault

        with self.assertRaises(StateFault):
            store_words(self.path, [message("hello", record="rec-1", source=None)])
        self.assertFalse(self.path.exists())

    def test_a_question_whose_time_has_no_zone_is_refused_and_not_stored(self):
        from symphron.record import StateFault

        text = "is this right?"
        question = Shown(
            agent="claude-code",
            session="sess-invented",
            message_id="rec-q",
            timestamp="2031-01-02T03:01:00",
            position=0,
            text=text,
            sha256=hashlib.sha256(text.encode()).hexdigest(),
            kind="question",
        )
        questions = Path(self.folder.name) / "questions.jsonl"
        with self.assertRaises(StateFault):
            store_questions(questions, QuestionLog(questions=[question]))
        self.assertFalse(questions.exists())

    def test_a_batch_with_one_bad_message_stores_none_of_it(self):
        from symphron.record import StateFault

        batch = [message("good", record="rec-1"), message("bad", record="rec-2", timestamp="bad")]
        with self.assertRaises(StateFault):
            store_words(self.path, batch)
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
