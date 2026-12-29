"""Edge cases in the projection and delivery layer that the third audit found."""

import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_hook import SESSION, HookCase
from test_hook_later_prompt import LaterPromptCase

import symphron.delivery.sources as delivery_sources
from symphron.delivery import session_state
from symphron.record import parse_body


class PromptWithAByteAPathCannotHold(LaterPromptCase):
    def test_a_prompt_naming_a_path_with_a_null_byte_still_brings_the_projection(self):
        text = self.ask(prompt="look at src/\x00x.py")
        self.assertIn("- T-1 ", text)


class IndentedGrammarField(unittest.TestCase):
    def test_an_indented_reading_opens_its_own_field(self):
        text = (
            "### D-1 · decision · active\n\n- Words: 「alpha」.\n  - Reading: A second reading.\n"
        )
        (item,) = parse_body(text)
        self.assertEqual(item.fields.get("Words"), "「alpha」.")
        self.assertEqual(item.fields.get("Reading"), "A second reading.")


class HeldWithABadPrompt(unittest.TestCase):
    def test_a_held_file_whose_prompt_is_not_text_starts_anew(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            path = session_state.held_path(home, "claude-code", "sess-1")
            path.parent.mkdir(parents=True)
            path.write_text(
                json.dumps(
                    {
                        "record": "invented",
                        "session": "sess-1",
                        "items": {},
                        "waiting": [],
                        "prompt": {},
                    }
                ),
                encoding="utf-8",
            )
            self.assertIsNone(session_state.held(home, "claude-code", "sess-1", "invented"))


class UnreadableRunningStatus(unittest.TestCase):
    def test_a_running_status_without_a_time_cannot_be_read(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "status.json"
            path.write_text(json.dumps({"state": "running"}), encoding="utf-8")
            record = {"ledgers": SimpleNamespace(status=lambda session: path)}
            said, _ = session_state.trouble(record, "sess-1", None, "2031-01-02T03:05:00Z")
        self.assertIn("cannot be read", said)


class ExpiredDeadline(HookCase):
    def test_an_expired_deadline_counts_every_byte_behind(self):
        source = delivery_sources.ClaudeCodeSource(self.transcript, frozenset())
        found = source.update(
            {"ledgers": self.ledgers, "sessions": []}, SESSION, time.monotonic() - 1
        )
        self.assertEqual(found["behind"], self.transcript.stat().st_size)
        self.assertEqual(found["waiting"], 0)
        self.assertFalse((self.ledgers / "cursors").exists())


class KilledUpdate(HookCase):
    def test_an_update_killed_while_reading_is_finished_by_a_later_update(self):
        from unittest import mock

        import test_extract_claude_code as claude_code

        from symphron.record import entries

        record = {"ledgers": self.ledgers, "sessions": []}
        source = delivery_sources.ClaudeCodeSource(self.transcript, frozenset())
        with mock.patch.object(delivery_sources, "read_claude_code", side_effect=SystemExit(137)):
            with self.assertRaises(SystemExit):
                source.update(record, SESSION, time.monotonic() + 30)
        other = self.transcript.parent / "other.jsonl"
        other.write_text(
            json.dumps(
                claude_code.user(
                    "A later word.", "u-2", origin={"kind": "human"}, promptSource="typed"
                )
            )
            + "\n",
            encoding="utf-8",
        )
        delivery_sources.ClaudeCodeSource(other, frozenset()).update(
            record, "other", time.monotonic() + 30
        )
        words = [entry["text"] for entry in entries(self.ledgers / "words.jsonl")]
        self.assertIn("Keep the public API unchanged.", words)
        self.assertIn("A later word.", words)


class AppliedFailure(HookCase):
    def test_a_failed_acknowledgement_rule_is_reported_with_what_was_read(self):
        from unittest import mock

        with mock.patch(
            "symphron.delivery.sources.destinations.applied", side_effect=OSError("odd")
        ):
            self.assertIsNone(self.run_hook("Stop"))
        status = self.status()
        self.assertEqual(status["state"], "failed")
        self.assertIn("OSError: odd", status["error"])
        self.assertIn("behind", status)


if __name__ == "__main__":
    unittest.main()
