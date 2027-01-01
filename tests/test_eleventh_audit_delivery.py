"""Eleventh audit: cli and delivery fixes — a failed prompt keeps its time, an expired deadline
counts a rewritten record from its start, a non-stamp update time, an empty Hermes directory and
the arguments of a bare `--json`."""

import io
import json
import os
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import test_extract_claude_code as claude_code
from hermes_store import session
from test_hook import SESSION, HookCase
from test_hook_hermes import HermesHook
from test_hook_later_prompt import LaterPromptCase

import symphron.delivery.sources as delivery_sources
from symphron.cli import main
from symphron.extraction import claude_code_record_beside


class FailedPromptKeepsTime(LaterPromptCase):
    def test_a_failed_projection_at_a_prompt_keeps_its_time_for_the_lapse_line(self):
        self.ask()
        self.settle()
        status = self.ledgers / "status" / f"{SESSION}.json"
        status.write_text(
            json.dumps({"state": "done", "updated_at": "2031-01-02T03:01:30Z"}), encoding="utf-8"
        )
        with mock.patch("symphron.delivery.context.read_record", side_effect=OSError("gone")):
            failed = self.ask()
        self.assertIn("failed", failed)
        self.assertIn(
            "No ledger update ran in this session since 2031-01-02 11:01:30+08:00",
            self.ask() or "",
        )


class NonStampUpdated(LaterPromptCase):
    def test_a_non_stamp_update_time_does_not_hide_the_lapse_line(self):
        self.ask()
        self.settle()
        status = self.ledgers / "status" / f"{SESSION}.json"
        status.write_text(
            json.dumps({"state": "done", "updated_at": "yesterday evening"}), encoding="utf-8"
        )
        said = self.ask()
        self.assertIn("No ledger update ran in this session", said)
        self.assertIn("yesterday evening", said)


class ExpiredBehind(HookCase):
    def test_an_expired_deadline_counts_a_rewritten_record_from_its_start(self):
        self.configure(sessions=(SESSION, "other-sess"))
        other = claude_code_record_beside(self.transcript, "other-sess")
        line = json.dumps(
            claude_code.user("Other word.", "u-2", origin={"kind": "human"}, promptSource="typed")
        )
        other.write_text(line + "\n", encoding="utf-8")
        record = {"ledgers": self.ledgers, "sessions": ["other-sess"]}
        source = delivery_sources.ClaudeCodeSource(self.transcript, frozenset())
        first = source.update(record, SESSION, time.monotonic() + 30)
        self.assertEqual(first["behind"], 0)
        replacement = None
        for size in range(1, 200):
            candidate = claude_code.user(
                "New " + "x" * size, "u-3", origin={"kind": "human"}, promptSource="typed"
            )
            if len(json.dumps(candidate)) == len(line):
                replacement = candidate
                break
        self.assertIsNotNone(replacement)
        other.write_text(json.dumps(replacement) + "\n", encoding="utf-8")
        self.assertEqual(other.stat().st_size, len(line) + 1)
        behind = source.update(record, SESSION, time.monotonic() - 1)
        self.assertEqual(behind["behind"], other.stat().st_size)


class HermesEmptyCwd(HermesHook):
    def test_an_empty_payload_directory_with_no_session_row_names_no_directory(self):
        output = self.by_directory(session(session_id="another"), cwd="") or {}
        self.assertIn("Hermes states no directory for this conversation", output.get("context", ""))


class JsonAlone(unittest.TestCase):
    def test_json_alone_reports_its_argument(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": folder}),
        ):
            out = io.StringIO()
            with redirect_stdout(out), redirect_stderr(out):
                code = main(["--json"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out.getvalue())["problem"]["evidence"], "--json")
