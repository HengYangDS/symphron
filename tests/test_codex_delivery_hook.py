"""The Codex delivery hook: run as Codex runs it, and driven through every path it takes."""

import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HOOK = Path(__file__).resolve().parents[1] / "adapters" / "codex" / "hooks" / "deliver.py"


def load_hook():
    spec = importlib.util.spec_from_file_location("symphron_codex_deliver", HOOK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class AsCodexRunsIt(unittest.TestCase):
    def test_it_runs_isolated_with_a_payload_on_stdin_and_prints_one_line(self):
        with tempfile.TemporaryDirectory() as data, tempfile.TemporaryDirectory() as work:
            Path(data, "enabled.json").write_text(json.dumps({"directories": [work]}))
            payload = {
                "hook_event_name": "SessionStart",
                "source": "compact",
                "cwd": work,
                "session_id": "s-1",
            }

            done = subprocess.run(
                [sys.executable, "-I", str(HOOK)],
                input=json.dumps(payload),
                capture_output=True,
                text=True,
                env={"SYMPHRON_HOME": data, "PATH": os.environ["PATH"]},
                timeout=20,
            )

            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(
                done.stdout.strip(),
                "symphron delivery check: SessionStart (compact) reached this session.",
            )


class EveryPath(unittest.TestCase):
    """Each way through main(): a status and the output, with nothing ever blocking a turn."""

    def run_main(self, raw, data_dir):
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": data_dir}),
            mock.patch.object(sys, "stdin", io.StringIO(raw)),
            redirect_stdout(out),
        ):
            status = load_hook().main()
        return status, out.getvalue()

    def test_inside_an_enabled_directory_it_logs_the_event_and_its_source(self):
        with tempfile.TemporaryDirectory() as data, tempfile.TemporaryDirectory() as work:
            Path(data, "enabled.json").write_text(json.dumps({"directories": [work]}))
            payload = {
                "hook_event_name": "UserPromptSubmit",
                "source": "vscode",
                "cwd": work,
                "session_id": "s-4",
            }

            status, out = self.run_main(json.dumps(payload), data)

            expected = "symphron delivery check: UserPromptSubmit (vscode) reached this session."
            self.assertEqual((status, out.strip()), (0, expected))
            logged = [
                json.loads(line) for line in Path(data, "deliveries.jsonl").read_text().splitlines()
            ]
            self.assertEqual(len(logged), 1)
            self.assertEqual(
                (logged[0]["event"], logged[0]["source"], logged[0]["session"]),
                ("UserPromptSubmit", "vscode", "s-4"),
            )

    def test_outside_the_enabled_directories_it_says_nothing_and_logs_nothing(self):
        with (
            tempfile.TemporaryDirectory() as data,
            tempfile.TemporaryDirectory() as work,
            tempfile.TemporaryDirectory() as elsewhere,
        ):
            Path(data, "enabled.json").write_text(json.dumps({"directories": [work]}))

            status, out = self.run_main(
                json.dumps({"hook_event_name": "SessionStart", "cwd": elsewhere}), data
            )

            self.assertEqual((status, out), (0, ""))
            self.assertFalse(Path(data, "deliveries.jsonl").exists())

    def test_anything_it_cannot_read_never_blocks_the_turn(self):
        with tempfile.TemporaryDirectory() as data, tempfile.TemporaryDirectory() as work:
            missing = object()
            cases = {
                "the payload is not JSON": ("not json", [work]),
                "no enabled list was written": (json.dumps({"cwd": work}), missing),
                "the payload names no working directory": (
                    json.dumps({"hook_event_name": "SessionStart"}),
                    [work],
                ),
                "the enabled list is not a list": (
                    json.dumps({"hook_event_name": "SessionStart", "cwd": work}),
                    5,
                ),
            }
            for name, (raw, enabled) in cases.items():
                with self.subTest(case=name):
                    Path(data, "deliveries.jsonl").unlink(missing_ok=True)
                    Path(data, "enabled.json").unlink(missing_ok=True)
                    if enabled is not missing:
                        Path(data, "enabled.json").write_text(json.dumps({"directories": enabled}))

                    status, out = self.run_main(raw, data)

                    self.assertEqual((status, out), (0, ""))
                    self.assertFalse(Path(data, "deliveries.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
