"""Secrets a store scans with the packaged scanner, and redactions stored once, on temporary
folders and invented messages."""

import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_record as record_tests

from symphron.extraction import QuestionLog, Shown
from symphron.record import entries, store_questions, store_words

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
        self.assertEqual(
            (entry["text"], entry["question"], entry["redacted"]),
            ("yes", "is this your token [已遮:github-pat]?", 1),
        )

    def test_a_secret_found_in_one_batch_is_redacted_in_the_next(self):

        from symphron.record import redact

        secret = "Zq8v9Xk2Lm4Np6Qr8St0"
        batch = [
            message(f'api_key = "{secret}"', record="rec-1"),
            message(f"I rotated {secret} today", record="rec-2"),
        ]
        rules = redact._redaction() | {"batch_texts": 1}
        with mock.patch.object(redact, "_redaction", return_value=rules):
            store_words(self.path, batch)
        stored = {entry["message_id"]: entry for entry in entries(self.path)}
        self.assertEqual(
            [(stored[r]["text"], stored[r]["redacted"]) for r in ("rec-1", "rec-2")],
            [
                ('api_key = "[已遮:generic-api-key]"', 1),
                ("I rotated [已遮:generic-api-key] today", 1),
            ],
        )

    def test_a_secret_crossing_the_join_between_two_texts_is_redacted_in_both(self):
        body = "MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC7" * 3
        first = "-----BEGIN PRIVATE KEY-----\n" + body[:40]
        second = body[40:] + "\n-----END PRIVATE KEY-----"
        store_words(self.path, [message(first, record="rec-1"), message(second, record="rec-2")])
        stored = {entry["message_id"]: entry for entry in entries(self.path)}
        # each text is replaced whole by the mark, its markers and its piece of the key included
        self.assertEqual(
            [(stored[r]["text"], stored[r]["redacted"]) for r in ("rec-1", "rec-2")],
            [("[已遮:private-key]", 1), ("[已遮:private-key]", 1)],
        )

    def test_a_report_that_is_not_a_list_of_findings_stores_nothing(self):
        import subprocess

        from symphron.record import RedactionUnavailable, redact

        for report in ('{"findings": []}', '[{"Secret": 5, "RuleID": "rule"}]'):
            with self.subTest(report=report):

                def run(argv, report=report, **named):
                    stdout = "8.30.1\n" if argv[1] == "version" else report
                    return subprocess.CompletedProcess(argv, 0, stdout, "")

                with (
                    mock.patch.object(redact.subprocess, "run", side_effect=run),
                    self.assertRaises(RedactionUnavailable),
                ):
                    store_words(self.path, [message("anything", record="rec-1")])
                self.assertFalse(self.path.exists())

    def test_a_reported_secret_inside_another_one_is_redacted_with_it(self):
        import json
        import subprocess

        from symphron.record import redact

        outer, inner = "Zq8v9Xk2Lm4Np6Qr8St0", "9Xk2Lm4N"
        report = json.dumps(
            [
                {"Secret": outer, "RuleID": "generic-api-key"},
                {"Secret": inner, "RuleID": "other-rule"},
            ]
        )

        def run(argv, **named):
            stdout = "8.30.1\n" if argv[1] == "version" else report
            return subprocess.CompletedProcess(argv, 0, stdout, "")

        with mock.patch.object(redact.subprocess, "run", side_effect=run):
            scanned = redact.redact_texts([f"key {outer} end"])
        self.assertEqual(scanned, [("key [已遮:generic-api-key] end", 1)])

    def test_overlapping_reported_secrets_are_replaced_as_one_span(self):
        import json
        import subprocess

        from symphron.record import redact

        report = json.dumps(
            [
                {"Secret": "abc", "RuleID": "rule-a"},
                {"Secret": "bcd", "RuleID": "rule-b"},
            ]
        )

        def run(argv, **named):
            stdout = "8.30.1\n" if argv[1] == "version" else report
            return subprocess.CompletedProcess(argv, 0, stdout, "")

        with mock.patch.object(redact.subprocess, "run", side_effect=run):
            scanned = redact.redact_texts(["abcd"])
        self.assertEqual(scanned, [("[已遮:rule-a]", 1)])

    def test_a_reported_secret_found_in_no_text_fails_closed(self):
        import json
        import subprocess

        from symphron.record import RedactionUnavailable, redact

        hidden = "never-scanned-secret-value"
        report = json.dumps([{"Secret": hidden, "RuleID": "generic-api-key"}])

        def run(argv, **named):
            stdout = "8.30.1\n" if argv[1] == "version" else report
            return subprocess.CompletedProcess(argv, 0, stdout, "")

        with (
            mock.patch.object(redact.subprocess, "run", side_effect=run),
            self.assertRaises(RedactionUnavailable) as raised,
        ):
            store_words(self.path, [message("anything", record="rec-1")])
        # boundary: the refusal names the scanner and never the value it reported
        self.assertEqual(
            str(raised.exception),
            "gitleaks reported a secret that was not found in the scanned texts",
        )
        self.assertFalse(self.path.exists())

    def test_a_message_stored_meanwhile_with_another_redaction_is_present(self):
        from dataclasses import asdict

        from symphron.record import append, record, word_key

        secret = "Zq8v9Xk2Lm4Np6Qr8St0"
        raw = f"token {secret} here"
        made = message(raw, record="rec-1")
        fields = {name: value for name, value in asdict(made).items() if value is not None}
        stored_first = {"kind": "words"} | fields | {"redacted": 0}

        def scan(texts, deadline=None):
            append(self.path, [stored_first], key=word_key)
            return [(text.replace(secret, "[已遮:generic-api-key]"), 1) for text in texts]

        with mock.patch.object(record, "redact_texts", side_effect=scan):
            self.assertEqual(store_words(self.path, [made]), (0, 1))
        self.assertEqual(len(list(entries(self.path))), 1)

    def test_a_redacted_message_stored_again_without_its_neighbour_is_present(self):

        from symphron.record import record, redact

        secret = "Zq8v9Xk2Lm4Np6Qr8St0"
        batch = [
            message(f'api_key = "{secret}"', record="rec-1"),
            message(f"I rotated {secret} today", record="rec-2"),
        ]
        rules = redact._redaction() | {"batch_texts": 1}
        with mock.patch.object(redact, "_redaction", return_value=rules):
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
        self.assertEqual(
            (entry["text"], entry["redacted"]), ("token [已遮:github-pat] // gitleaks:allow", 1)
        )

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
        # boundary: the raw secret reaches no byte the product writes or sends, in any field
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
        self.assertFalse(redacted_matches("a [已遮:github-pat] b", "a b"))
        self.assertFalse(redacted_matches("prefix [已遮:github-pat] suffix", "x suffix"))
        self.assertTrue(redacted_matches("a [已遮:github-pat", "a [已遮:github-pat"))
        self.assertFalse(redacted_matches("a [已遮:github-pat", "a ghp_abc"))
        self.assertTrue(redacted_matches("a [已遮:github-pat]", "a [已遮:github-pat"))
        self.assertTrue(redacted_matches("[已遮:github-pat]", ""))
        self.assertTrue(redacted_matches("a [已遮:a] x [已遮:b] b", "a 1 x 22 b"))
        self.assertFalse(redacted_matches("a [已遮:a] x [已遮:b] b", "a 1 b x 22"))
        self.assertFalse(redacted_matches("a [已遮:a] x [已遮:b] b", "a 1 y 22 b"))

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

    def test_a_redacted_question_read_again_with_different_text_is_scanned_and_stops(self):

        from symphron.record import RewrittenWords, redact_texts

        fields = dict(
            agent="claude-code",
            session="sess-invented",
            message_id="rec-q",
            timestamp="2031-01-02T03:01:00.000Z",
            position=0,
            kind="question",
        )
        asked_with_token = f"is this your token {TOKEN}?"
        questions = Path(self.folder.name) / "questions.jsonl"
        store_questions(
            questions,
            QuestionLog(
                questions=[
                    Shown(
                        text=asked_with_token,
                        sha256=hashlib.sha256(asked_with_token.encode()).hexdigest(),
                        **fields,
                    )
                ]
            ),
        )
        self.assertEqual(next(entries(questions))["redacted"], 1)
        asked_again = "and is this your passphrase?"
        scanned = []

        def recorded(texts, deadline=None):
            scanned.append(list(texts))
            return redact_texts(texts, deadline)

        with mock.patch("symphron.record.record.redact_texts", side_effect=recorded):
            with self.assertRaises(RewrittenWords):
                store_questions(
                    questions,
                    QuestionLog(
                        questions=[
                            Shown(
                                text=asked_again,
                                sha256=hashlib.sha256(asked_again.encode()).hexdigest(),
                                **fields,
                            )
                        ]
                    ),
                )
        self.assertEqual(scanned, [[asked_again]])

    def test_a_question_store_cut_at_its_deadline_leaves_the_rest_for_a_reread(self):

        from symphron.record import Unfinished
        from symphron.record import record as record_module

        fields = dict(
            agent="claude-code",
            session="sess-invented",
            message_id="rec-q",
            timestamp="2031-01-02T03:01:00.000Z",
            kind="question",
        )
        texts = ["first question?", "second question?"]
        shown = [
            Shown(
                text=text,
                sha256=hashlib.sha256(text.encode()).hexdigest(),
                position=index,
                **fields,
            )
            for index, text in enumerate(texts)
        ]
        questions = Path(self.folder.name) / "questions.jsonl"
        real = record_module.redact_texts

        def cut(values, deadline=None):
            return real(values, deadline)[:1]

        with mock.patch.object(record_module, "redact_texts", side_effect=cut):
            with self.assertRaises(Unfinished) as raised:
                store_questions(questions, QuestionLog(questions=shown))
        self.assertEqual((raised.exception.stored, raised.exception.left), (1, 1))
        self.assertEqual([entry["text"] for entry in entries(questions)], texts[:1])
        scanned = []

        def recorded(values, deadline=None):
            scanned.append(list(values))
            return real(values, deadline)

        with mock.patch.object(record_module, "redact_texts", side_effect=recorded):
            self.assertEqual(store_questions(questions, QuestionLog(questions=shown)), (1, 1))
        self.assertEqual(scanned, [texts[1:]])

    def test_a_question_store_without_a_scanner_stores_nothing(self):

        from symphron.record import RedactionUnavailable, redact

        text = "is this right?"
        question = Shown(
            agent="claude-code",
            session="sess-invented",
            message_id="rec-q",
            timestamp="2031-01-02T03:01:00.000Z",
            position=0,
            text=text,
            sha256=hashlib.sha256(text.encode()).hexdigest(),
            kind="question",
        )
        questions = Path(self.folder.name) / "questions.jsonl"
        with (
            mock.patch.object(redact, "_scanner", return_value=None),
            self.assertRaises(RedactionUnavailable) as raised,
        ):
            store_questions(questions, QuestionLog(questions=[question]))
        self.assertIn("is not on PATH", str(raised.exception))
        self.assertFalse(questions.exists())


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
