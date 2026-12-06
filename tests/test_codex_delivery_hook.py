"""The Codex delivery hook, run as Codex runs it: a payload on stdin, context on stdout."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "adapters" / "codex" / "hooks" / "deliver.py"


class CodexDeliveryHook(unittest.TestCase):
    def run_hook(self, payload, data_dir):
        return subprocess.run(
            [sys.executable, "-I", str(HOOK)],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            env={"SYMPHRON_HOME": str(data_dir), "PATH": os.environ["PATH"]},
            timeout=20,
        )

    def test_inside_an_enabled_directory_it_names_the_event_and_logs_its_source(self):
        with tempfile.TemporaryDirectory() as data, tempfile.TemporaryDirectory() as work:
            Path(data, "enabled.json").write_text(json.dumps({"directories": [work]}))
            payload = {
                "hook_event_name": "SessionStart",
                "source": "compact",
                "cwd": work,
                "session_id": "s-1",
            }

            done = self.run_hook(payload, data)

            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(
                done.stdout.strip(),
                "symphron delivery check: SessionStart (compact) reached this session.",
            )
            logged = [
                json.loads(line) for line in Path(data, "deliveries.jsonl").read_text().splitlines()
            ]
            self.assertEqual(len(logged), 1)
            self.assertEqual(
                (logged[0]["event"], logged[0]["source"], logged[0]["session"]),
                ("SessionStart", "compact", "s-1"),
            )

    def test_outside_the_enabled_directories_it_says_nothing_and_logs_nothing(self):
        with (
            tempfile.TemporaryDirectory() as data,
            tempfile.TemporaryDirectory() as work,
            tempfile.TemporaryDirectory() as elsewhere,
        ):
            Path(data, "enabled.json").write_text(json.dumps({"directories": [work]}))

            done = self.run_hook(
                {"hook_event_name": "UserPromptSubmit", "cwd": elsewhere, "session_id": "s-2"}, data
            )

            self.assertEqual((done.returncode, done.stdout), (0, ""))
            self.assertFalse(Path(data, "deliveries.jsonl").exists())

    def test_without_any_enabled_directory_it_stays_silent(self):
        with tempfile.TemporaryDirectory() as data, tempfile.TemporaryDirectory() as work:
            done = self.run_hook(
                {"hook_event_name": "UserPromptSubmit", "cwd": work, "session_id": "s-3"}, data
            )

            self.assertEqual((done.returncode, done.stdout), (0, ""))

    def test_a_payload_it_cannot_read_never_blocks_the_turn(self):
        with tempfile.TemporaryDirectory() as data:
            done = subprocess.run(
                [sys.executable, "-I", str(HOOK)],
                input="not json",
                capture_output=True,
                text=True,
                env={"SYMPHRON_HOME": data, "PATH": os.environ["PATH"]},
                timeout=20,
            )

            self.assertEqual((done.returncode, done.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
