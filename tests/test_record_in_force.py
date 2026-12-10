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


class DefectsFoundByReview(Case):
    """Each test names a state the product must report rather than crash on, or a rule it must
    hold across both entry points that read the same configuration."""

    def test_a_body_that_is_not_utf8_is_reported(self):
        self.write_config(scope=[self.inside])
        self.body.write_bytes(b"\xff\xfe")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("cannot be read", out)

    def test_a_body_the_grammar_refuses_is_reported(self):
        self.write_config(scope=[self.inside])
        self.body.write_text(BODY + "### not a heading the grammar knows\n", encoding="utf-8")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("cannot be read", out)

    def test_a_status_ledger_that_is_not_an_object_is_skipped(self):
        self.write_config(scope=[self.inside])
        folder = self.home / "records" / "invented" / "status"
        folder.mkdir(parents=True)
        (folder / "s.json").write_text("[]", encoding="utf-8")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("ledger update: none", out)

    def test_two_scopes_of_one_init_that_overlap_are_refused(self):
        code, out = self.run_cli(
            "record",
            "init",
            "--body",
            str(self.body),
            "--scope",
            str(self.root),
            "--scope",
            str(self.inside),
            "--until",
            "2099-12-31",
        )
        self.assertNotEqual(code, 0)
        self.assertIn("overlap", out.lower())
        self.assertFalse((self.home / "config.toml").exists())

    def test_a_relative_scope_in_a_hand_written_config_is_refused_by_both(self):
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            'scope = ["relative/dir"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        code, out = self.run_cli("record", "status")
        self.assertNotEqual(code, 0)
        self.assertIn("absolute", out)
        output = handle(self.prompt(self.inside), self.home, today="2026-12-10")
        self.assertIn("absolute", json.dumps(output, ensure_ascii=False))

    def test_an_unquoted_date_in_a_hand_written_config_is_accepted_by_both(self):
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{self.inside}"]\nuntil = 2031-06-30\n',
            encoding="utf-8",
        )
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("2031-06-30", out)
        self.assertIsNotNone(handle(self.prompt(self.inside), self.home, today="2026-12-10"))

    def test_a_path_with_a_newline_is_escaped_and_the_config_stays_readable(self):
        weird = self.root / "new\nline"
        weird.mkdir()
        self.write_config(scope=[self.inside])
        code, out = self.run_cli(
            "record",
            "init",
            "--body",
            str(self.body),
            "--scope",
            str(weird),
            "--until",
            "2099-12-31",
            "--name",
            "second",
        )
        self.assertEqual(code, 0, out)
        code, again = self.run_cli("record", "status")
        self.assertEqual(code, 0, again)
        self.assertIn("second", again)

    def test_a_ledgers_folder_that_is_a_file_leaves_the_config_alone(self):
        (self.home / "records").mkdir()
        (self.home / "records" / self.body.stem).write_text("not a folder", encoding="utf-8")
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
        self.assertNotEqual(code, 0)
        self.assertIn("cannot be created", out)
        self.assertFalse((self.home / "config.toml").exists())

    def test_status_reports_the_last_delivery_size_and_the_carriers(self):
        self.write_config(scope=[self.inside])
        handle(self.prompt(self.inside), self.home, today="2026-12-10")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("characters", out)
        self.assertIn("carriers", out)

    def test_status_names_the_command_that_extends_an_expired_record(self):
        self.write_config(scope=[self.inside], until="2020-01-01")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("expired", out)
        self.assertIn("--until", out)


class WhereTheLineGoes(Case):
    """The line for a directory no record covers reaches each agent through the channel that
    agent reads, and an expired record still holds its scope."""

    def hermes(self, cwd, **more):
        return {
            "hook_event_name": "pre_llm_call",
            "session_id": SESSION,
            "cwd": str(cwd),
            **more,
        }

    def codex_start(self, cwd):
        return {
            "hook_event_name": "SessionStart",
            "session_id": SESSION,
            "cwd": str(cwd),
            "source": "startup",
        }

    def test_hermes_hears_it_on_the_first_turn(self):
        from symphron.delivery import handle_hermes

        self.write_config(scope=[self.inside])
        output = handle_hermes(
            self.hermes(self.outside, extra={"is_first_turn": True}),
            self.home,
            today="2026-12-10",
        )
        self.assertIn("no record covers", output["context"])
        self.assertIn(str(self.outside), output["context"])

    def test_hermes_says_nothing_on_a_later_turn(self):
        from symphron.delivery import handle_hermes

        self.write_config(scope=[self.inside])
        output = handle_hermes(
            self.hermes(self.outside, extra={"is_first_turn": False}),
            self.home,
            today="2026-12-10",
        )
        self.assertIsNone(output)

    def test_codex_hears_it_at_a_session_start(self):
        from symphron.delivery import handle_codex

        self.write_config(scope=[self.inside])
        output = handle_codex(self.codex_start(self.outside), self.home, today="2026-12-10")
        self.assertIn("no record covers", output["systemMessage"])

    def test_an_expired_record_still_holds_its_scope(self):
        """Its directory is covered, so a session started there is not told that no record
        covers it; the record itself is simply not in force, and the session is not served."""
        self.write_config(scope=[self.inside], until="2020-01-01")
        self.assertIsNone(handle(self.start_of(self.inside), self.home, today="2026-12-10"))

    def start_of(self, cwd):
        return {
            "hook_event_name": "SessionStart",
            "session_id": SESSION,
            "cwd": str(cwd),
            "source": "startup",
        }

    def test_a_directory_reached_through_a_symbolic_link_is_the_same_place(self):
        link = self.root / "link"
        link.symlink_to(self.outside)
        self.write_config(scope=[self.outside])
        output = handle(self.prompt(link), self.home, today="2026-12-10")
        self.assertIsNotNone(output)
        self.assertIn("Keep the public API unchanged.", json.dumps(output, ensure_ascii=False))
