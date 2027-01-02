"""Eleventh audit: record core fixes — TOML lines split only at newlines, a malformed words hash,
rows of another kind in the words and questions ledgers, and long numeric arguments."""

import datetime as dt
import hashlib
import io
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from symphron.cli import main
from symphron.extraction import Message, QuestionLog, Shown
from symphron.record import (
    DestinationFault,
    Ledgers,
    RedactionUnavailable,
    StateFault,
    adopt,
    append,
    compute,
    config,
    destinations,
    redact,
    registry,
    rows,
    store_questions,
    store_words,
    view,
)

NOW = "2026-12-19T08:00:00Z"
BODY = "### D-1 · decision · active\n\n- Words: 「Keep it」.\n"
SEPARATORS = ("\u0085", "\u2028", "\u2029")


class ConfigLines(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        root = Path(self.folder.name)
        self.home = root / "symphron"
        self.home.mkdir()
        self.scope = root / "work"
        self.scope.mkdir()
        self.body = root / "body.md"
        self.body.write_text(BODY, encoding="utf-8")

    def table(self, extra=""):
        return (
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{self.scope}"]\n{extra}until = "2099-12-31"\n'
        )

    def test_extend_ignores_an_until_after_a_separator_in_a_comment(self):
        for sep in SEPARATORS:
            with self.subTest(sep=repr(sep)):
                comment = f'# note: x{sep}until = "2000-01-01"\n'
                config.path_of(self.home).write_text(self.table() + comment, encoding="utf-8")
                registry.extend(self.home, name="invented", until="2100-06-30")
                text = config.path_of(self.home).read_text(encoding="utf-8")
                self.assertIn(f'# note: x{sep}until = "2000-01-01"', text)
                self.assertIn('until = "2100-06-30"', text)

    def test_extend_reads_a_string_holding_a_separator(self):
        for sep in SEPARATORS:
            with self.subTest(sep=repr(sep)):
                note = f'note = "hello{sep}until = \\"2000-01-01\\""\n'
                config.path_of(self.home).write_text(self.table() + note, encoding="utf-8")
                registry.extend(self.home, name="invented", until="2100-06-30")
                text = config.path_of(self.home).read_text(encoding="utf-8")
                self.assertIn(note, text)
                self.assertIn('until = "2100-06-30"', text)

    def test_extend_keeps_the_last_character_of_a_line_without_a_line_break(self):
        text = self.table().rstrip("\n") + " # keep me"
        config.path_of(self.home).write_text(text, encoding="utf-8")
        registry.extend(self.home, name="invented", until="2100-06-30")
        written = config.path_of(self.home).read_text(encoding="utf-8")
        self.assertIn('until = "2100-06-30" # keep me', written)

    def test_an_inline_record_after_a_separator_in_a_string_is_refused(self):
        for sep in SEPARATORS:
            with self.subTest(sep=repr(sep)):
                config.path_of(self.home).write_text(
                    f'note = "a{sep}[whatever]"\n'
                    f'record = [{{name = "invented", body = "{self.body}", '
                    f'scope = ["{self.scope}"], until = "2099-12-31"}}]\n',
                    encoding="utf-8",
                )
                with self.assertRaises(config.ConfigFault):
                    config.records(self.home, dt.date(2026, 12, 31))


class WordsHash(unittest.TestCase):
    def test_a_non_string_or_empty_hash_is_a_destination_fault(self):
        for sha in ([], "", None, 5):
            with self.subTest(sha=sha):
                with tempfile.TemporaryDirectory() as folder:
                    root = Path(folder)
                    ledgers = Ledgers(root / "ledgers")
                    ledgers.folder.mkdir()
                    body = root / "body.md"
                    body.write_text(BODY, encoding="utf-8")
                    adopt(ledgers, body, NOW)
                    self.refuse(ledgers, sha)

    def refuse(self, ledgers, sha):
        ledgers.words.unlink(missing_ok=True)
        row = {
            "kind": "words",
            "message_id": "m-1",
            "sha256": sha,
            "text": "hi",
            "agent": "codex",
            "session": "s-1",
            "timestamp": "2026-12-19T08:00:00.000Z",
            "source": "own",
        }
        append(ledgers.words, [row])
        with self.assertRaises(DestinationFault):
            destinations.set_destination(
                ledgers,
                message="m-1",
                item=None,
                none="question",
                agent="codex",
                session="s-1",
                now=NOW,
            )


class OtherKindRows(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        root = Path(self.folder.name)
        self.ledgers = Ledgers(root / "ledgers")
        self.ledgers.folder.mkdir()
        body = root / "body.md"
        body.write_text(BODY, encoding="utf-8")
        adopt(self.ledgers, body, NOW)

    def message(self, mid, text):
        return Message(
            source="own",
            text=text,
            sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
            agent="claude-code",
            session="sess-invented",
            message_id=mid,
            timestamp="2027-01-01T00:00:00.000Z",
            evidence="invented",
        )

    def test_store_words_and_agreement_skip_another_kind_row(self):
        append(self.ledgers.words, [{"kind": "note", "text": "something else"}])
        self.assertEqual(store_words(self.ledgers.words, [self.message("m-1", "hi")]), (1, 0))
        self.ledgers.agreement()

    def test_an_other_kind_row_with_the_same_identity_does_not_block_a_word(self):
        message = self.message("m-1", "hi")
        row = {
            "kind": "note",
            "agent": message.agent,
            "session": message.session,
            "message_id": message.message_id,
            "timestamp": message.timestamp,
        }
        append(self.ledgers.words, [row])
        self.assertEqual(store_words(self.ledgers.words, [message]), (1, 0))

    def test_another_kind_row_with_words_fields_is_not_a_word(self):
        append(
            self.ledgers.words,
            [
                {
                    "kind": "other",
                    "agent": "claude-code",
                    "session": "s",
                    "message_id": "m-other",
                    "timestamp": "2027-01-01T00:00:00Z",
                    "source": "own",
                    "text": "继续",
                    "sha256": hashlib.sha256("继续".encode()).hexdigest(),
                }
            ],
        )
        self.assertEqual(
            destinations.counts(self.ledgers), {"destined": 0, "undestined": 0, "rule": 0}
        )
        item = SimpleNamespace(id="D-1", quotes=["继续"])
        self.assertEqual(view.verify_quotes([item], self.ledgers), {("D-1", "继续"): None})

    def test_set_destination_refuses_a_row_of_another_kind(self):
        append(
            self.ledgers.words,
            [
                {
                    "kind": "other",
                    "agent": "codex",
                    "session": "s-1",
                    "message_id": "m-other",
                    "timestamp": "2027-01-01T00:00:00Z",
                    "source": "own",
                    "text": "继续",
                    "sha256": rows.text_hash("继续"),
                }
            ],
        )
        with self.assertRaises(DestinationFault):
            destinations.set_destination(
                self.ledgers,
                message="m-other",
                item=None,
                none="question",
                agent="codex",
                session="s-1",
                now=NOW,
            )

    def test_a_kindless_row_with_word_fields_is_not_a_word_anywhere(self):
        append(
            self.ledgers.words,
            [
                {
                    "agent": "codex",
                    "session": "s-1",
                    "message_id": "m-kindless",
                    "timestamp": "2027-01-01T00:00:00Z",
                    "source": "own",
                    "text": "继续",
                    "sha256": rows.text_hash("继续"),
                }
            ],
        )
        compute(self.ledgers)
        self.assertEqual(
            destinations.counts(self.ledgers), {"destined": 0, "undestined": 0, "rule": 0}
        )
        item = SimpleNamespace(id="D-1", quotes=["继续"])
        self.assertEqual(view.verify_quotes([item], self.ledgers), {("D-1", "继续"): None})
        with self.assertRaises(DestinationFault):
            destinations.set_destination(
                self.ledgers,
                message="m-kindless",
                item=None,
                none="question",
                agent="codex",
                session="s-1",
                now=NOW,
            )

    def test_a_kindless_row_with_word_fields_is_refused(self):
        row = {
            "agent": "claude-code",
            "session": "sess-invented",
            "message_id": "m-1",
            "timestamp": "2027-01-01T00:00:00.000Z",
            "source": "own",
            "text": "hi",
            "sha256": hashlib.sha256(b"hi").hexdigest(),
        }
        append(self.ledgers.words, [row])
        with self.assertRaises(StateFault):
            store_words(self.ledgers.words, [self.message("m-1", "hi")])

    def test_store_questions_stops_on_a_row_of_another_kind(self):
        append(self.ledgers.questions, [{"kind": "note", "text": "something else"}])
        question = Shown(
            agent="claude-code",
            session="sess-invented",
            message_id="rec-q",
            timestamp="2027-01-01T00:00:00.000Z",
            position=0,
            text="Which?",
            sha256=hashlib.sha256(b"Which?").hexdigest(),
            kind="question",
        )
        with self.assertRaises(StateFault):
            store_questions(self.ledgers.questions, QuestionLog(questions=[question]))


class LongNumbers(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        root = Path(self.folder.name)
        self.home = root / "symphron"
        self.home.mkdir()
        self.scope = root / "work"
        self.scope.mkdir()
        self.body = root / "body.md"
        self.body.write_text(BODY, encoding="utf-8")
        self.huge = "9" * 5000

    def run_cli(self, argv):
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}),
            redirect_stdout(out),
            redirect_stderr(out),
        ):
            code = main(argv)
        return code, out.getvalue()

    def test_a_huge_budget_is_refused(self):
        code, out = self.run_cli(
            [
                "record",
                "init",
                "--body",
                str(self.body),
                "--scope",
                str(self.scope),
                "--until",
                "2099-12-31",
                "--budget",
                self.huge,
            ]
        )
        self.assertEqual(code, 1)
        self.assertIn("refused", out)

    def test_a_huge_limit_is_a_usage_refusal(self):
        code, out = self.run_cli(["destination", "list", "--limit", self.huge])
        self.assertEqual(code, 2)
        self.assertIn("usage", out.lower())

    def test_a_huge_scanner_version_number_is_unavailable(self):
        def run(argv, **named):
            return subprocess.CompletedProcess(argv, 0, self.huge + "\n", "")

        message = Message(
            source="own",
            text="anything",
            sha256=hashlib.sha256(b"anything").hexdigest(),
            agent="claude-code",
            session="s",
            message_id="m-1",
            timestamp="2027-01-01T00:00:00Z",
            evidence="invented",
        )
        with (
            mock.patch.object(redact.subprocess, "run", side_effect=run),
            self.assertRaises(RedactionUnavailable),
        ):
            store_words(self.ledgers_path(), [message])

    def ledgers_path(self):
        return self.home / "records" / "invented" / "words.jsonl"
