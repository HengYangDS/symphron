"""A record in force: the product creates it, reports its state, and serves a session by where it
works; on invented records only."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import test_extract_claude_code as claude_code

from symphron.cli import main
from symphron.delivery import handle

SESSION = claude_code.SESSION
BODY = """### D-1 · decision · active

- Words: 「Keep the public API unchanged.」
- Reading: The public API stays as it is.
"""


class Case(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        self.home = self.root / "symphron"
        self.home.mkdir()
        self.body = self.root / "record.md"
        self.body.write_text(BODY, encoding="utf-8")
        self.inside = self.root / "work"
        self.inside.mkdir()
        self.outside = self.root / "elsewhere"
        self.outside.mkdir()

    def tearDown(self):
        self.folder.cleanup()

    def write_config(self, scope=None, sessions=(), until="2099-12-31", name="invented"):
        lines = ["[[record]]", f'name = "{name}"', f'body = "{self.body}"']
        if scope is not None:
            roots = ", ".join(f'"{root}"' for root in scope)
            lines.append(f"scope = [{roots}]")
        if sessions:
            listed = ", ".join(f'"{s}"' for s in sessions)
            lines.append(f"sessions = [{listed}]")
        lines.append(f'until = "{until}"')
        (self.home / "config.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def prompt(self, cwd):
        return {
            "hook_event_name": "UserPromptSubmit",
            "session_id": SESSION,
            "cwd": str(cwd),
        }

    def run_cli(self, *arguments):
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}),
            redirect_stdout(out),
            redirect_stderr(out),
        ):
            code = main(list(arguments))
        return code, out.getvalue()


class ServingByScope(Case):
    def test_a_session_inside_the_scope_is_served(self):
        self.write_config(scope=[self.inside])
        output = handle(self.prompt(self.inside), self.home, today="2026-12-10")
        self.assertIsNotNone(output)
        self.assertIn("Keep the public API unchanged.", json.dumps(output, ensure_ascii=False))

    def test_a_session_outside_every_scope_is_not_served(self):
        self.write_config(scope=[self.inside])
        self.assertIsNone(handle(self.prompt(self.outside), self.home, today="2026-12-10"))

    def test_a_session_under_a_scope_root_is_served(self):
        self.write_config(scope=[self.root])
        self.assertIsNotNone(handle(self.prompt(self.outside), self.home, today="2026-12-10"))

    def test_a_record_with_sessions_and_no_scope_still_serves_them(self):
        self.write_config(sessions=[SESSION])
        self.assertIsNotNone(handle(self.prompt(self.outside), self.home, today="2026-12-10"))

    def test_sessions_narrow_a_record_that_also_declares_a_scope(self):
        self.write_config(scope=[self.inside], sessions=["another-session"])
        self.assertIsNone(handle(self.prompt(self.inside), self.home, today="2026-12-10"))

    def test_a_record_needs_a_scope_or_a_session_list(self):
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        output = handle(self.prompt(self.inside), self.home, today="2026-12-10")
        self.assertIn("scope", json.dumps(output, ensure_ascii=False))

    def test_two_records_with_overlapping_scopes_are_refused(self):
        self.write_config(scope=[self.root])
        path = self.home / "config.toml"
        path.write_text(
            path.read_text(encoding="utf-8")
            + f'\n[[record]]\nname = "second"\nbody = "{self.body}"\n'
            f'scope = ["{self.inside}"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        output = handle(self.prompt(self.inside), self.home, today="2026-12-10")
        self.assertIn("overlap", json.dumps(output, ensure_ascii=False).lower())


class ASessionStartOutsideEveryScope(Case):
    def start(self, cwd, source="startup"):
        return {
            "hook_event_name": "SessionStart",
            "session_id": SESSION,
            "cwd": str(cwd),
            "source": source,
        }

    def test_a_start_outside_every_scope_names_the_directory_and_the_check(self):
        self.write_config(scope=[self.inside])
        output = handle(self.start(self.outside), self.home, today="2026-12-10")
        text = json.dumps(output, ensure_ascii=False)
        self.assertIn(str(self.outside), text)
        self.assertIn("symphron install --check", text)
        self.assertFalse((self.home / "records" / "invented" / "deliveries.jsonl").exists())

    def test_a_start_inside_a_scope_delivers_and_says_no_such_thing(self):
        self.write_config(scope=[self.inside])
        output = handle(self.start(self.inside, source="resume"), self.home, today="2026-12-10")
        text = json.dumps(output, ensure_ascii=False)
        self.assertIn("Keep the public API unchanged.", text)
        self.assertNotIn("No record covers", text)

    def test_a_configuration_of_session_ids_only_says_nothing(self):
        self.write_config(sessions=[SESSION])
        self.assertIsNone(handle(self.start(self.outside), self.home, today="2026-12-10"))


class CreatingTheRecord(Case):
    def test_init_writes_the_declaration_and_leaves_the_body_alone(self):
        before = (self.body.read_bytes(), self.body.stat().st_mtime_ns)
        code, out = self.run_cli(
            "record",
            "init",
            "--body",
            str(self.body),
            "--scope",
            str(self.inside),
            "--until",
            "2099-12-31",
        )
        self.assertEqual(code, 0, out)
        text = (self.home / "config.toml").read_text(encoding="utf-8")
        self.assertIn("[[record]]", text)
        self.assertIn(str(self.body), text)
        self.assertTrue((self.home / "records").is_dir())
        self.assertEqual((self.body.read_bytes(), self.body.stat().st_mtime_ns), before)

    def test_init_refuses_a_body_that_is_not_absolute(self):
        code, _ = self.run_cli("record", "init", "--body", "record.md", "--scope", str(self.inside))
        self.assertNotEqual(code, 0)
        self.assertFalse((self.home / "config.toml").exists())

    def test_init_refuses_a_scope_another_record_holds(self):
        self.write_config(scope=[self.root])
        code, out = self.run_cli(
            "record",
            "init",
            "--body",
            str(self.body),
            "--scope",
            str(self.inside),
            "--until",
            "2099-12-31",
            "--name",
            "second",
        )
        self.assertNotEqual(code, 0)
        self.assertIn("overlap", out.lower())
        self.assertFalse("second" in (self.home / "config.toml").read_text(encoding="utf-8"))

    def test_init_refuses_a_scope_that_holds_another_records(self):
        self.write_config(scope=[self.inside])
        code, out = self.run_cli(
            "record",
            "init",
            "--body",
            str(self.body),
            "--scope",
            str(self.root),
            "--until",
            "2099-12-31",
            "--name",
            "second",
        )
        self.assertNotEqual(code, 0)
        self.assertIn("overlap", out.lower())


class ReportingTheRecord(Case):
    def test_status_names_the_record_and_counts_its_items(self):
        self.write_config(scope=[self.inside])
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("invented", out)
        self.assertIn("1", out)

    def test_status_names_an_expired_record(self):
        self.write_config(scope=[self.inside], until="2020-01-01")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("expired", out.lower())

    def test_a_body_deleted_after_the_declaration_is_reported_not_crashed(self):
        self.write_config(scope=[self.inside])
        self.body.unlink()
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("invented", out)
        self.assertIn("cannot be read", out)

    def test_a_body_changed_after_the_declaration_shows_both_hashes(self):
        self.write_config(scope=[self.inside])
        self.body.write_text(BODY + "\n", encoding="utf-8")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("sha256:"), 2)
