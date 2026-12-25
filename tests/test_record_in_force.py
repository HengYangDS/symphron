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

from symphron.cli import main
from symphron.delivery import handle
from symphron.record import Ledgers, adopt

# This module serves and reports records only, so its session id is its own; it borrows nothing
# from another test module.
SESSION = "5e551e11-2222-4333-8444-555555555555"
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
        ledgers = Ledgers(self.home / "records" / name)
        if not ledgers.items.exists():
            adopt(ledgers, self.body, "2026-12-19T08:00:00Z")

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

    def beside(self, names, until="2099-12-31", more=""):
        """What a prompt brings when a record without a scope names sessions before one with one."""
        self.write_config(scope=[self.inside])
        path = self.home / "config.toml"
        path.write_text(
            f'[[record]]\nname = "named"\nbody = "{self.body}"\n{names}\nuntil = "{until}"\n\n'
            + path.read_text(encoding="utf-8")
            + more,
            encoding="utf-8",
        )
        with (
            mock.patch.dict("os.environ", {"CLAUDE_CODE_HOST_SESSION_ID": "conversation-1"}),
            tempfile.TemporaryDirectory() as held,
            mock.patch("symphron.delivery.session_state.held_path", return_value=Path(held) / "s"),
        ):
            output = handle(self.prompt(self.inside), self.home, today="2026-12-10")
        return json.dumps(output, ensure_ascii=False)

    def test_the_record_that_names_a_session_serves_it_inside_the_scope_of_another(self):
        self.write_config(name="named", scope=[self.inside])  # adopts the body for each name
        named = f'sessions = ["{SESSION}"]'
        self.assertIn("Record named: ", self.beside(named))
        self.assertIn("Record named: ", self.beside('conversations = ["conversation-1"]'))
        self.assertIn("Record invented: ", self.beside('sessions = ["another-session"]'))
        self.assertIn("Record invented: ", self.beside(named, until="2026-12-09"))

    def test_a_session_that_two_records_name_is_refused(self):
        text = self.beside(f'sessions = ["{SESSION}"]', more='conversations = ["conversation-1"]\n')
        self.assertIn("served by records 'named' and 'invented'", text)

    def test_the_same_record_served_by_scope_is_not_an_ambiguity(self):
        self.write_config(scope=[self.inside], sessions=[SESSION])
        output = handle(self.prompt(self.inside), self.home, today="2026-12-10")
        # a projection and no fault: one record serves, so the output is the hook's context only
        self.assertEqual(list(output), ["hookSpecificOutput"])
        self.assertEqual(output["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")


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
        # the projection alone: no system message naming an uncovered directory
        self.assertEqual(list(output), ["hookSpecificOutput"])
        self.assertIn(
            "Keep the public API unchanged.",
            output["hookSpecificOutput"]["additionalContext"],
        )

    def test_a_configuration_of_session_ids_only_says_nothing(self):
        self.write_config(sessions=[SESSION])
        self.assertIsNone(handle(self.start(self.outside), self.home, today="2026-12-10"))


class ServingThroughEveryAgent(Case):
    """Each agent's own hook serves a session by the place it works in, and a record that names its
    sessions and declares no scope serves exactly those through every hook."""

    def hermes(self, cwd, session=SESSION):
        return {
            "hook_event_name": "pre_llm_call",
            "session_id": session,
            "cwd": str(cwd),
        }

    def codex(self, cwd, session=SESSION):
        return {
            "hook_event_name": "UserPromptSubmit",
            "session_id": session,
            "cwd": str(cwd),
        }

    def test_hermes_inside_a_scope_receives_the_projection(self):
        from symphron.delivery import handle_hermes

        self.write_config(scope=[self.inside])
        output = handle_hermes(self.hermes(self.inside), self.home, today="2026-12-10")
        self.assertIn("Keep the public API unchanged.", output["context"])

    def test_codex_inside_a_scope_receives_the_projection(self):
        from symphron.delivery import handle_codex

        self.write_config(scope=[self.inside])
        output = handle_codex(self.codex(self.inside), self.home, today="2026-12-10")
        self.assertIn("Keep the public API unchanged.", json.dumps(output, ensure_ascii=False))

    def test_a_record_with_no_scope_serves_its_session_through_every_hook(self):
        from symphron.delivery import handle_codex, handle_hermes

        self.write_config(sessions=[SESSION])
        hermes = handle_hermes(self.hermes(self.outside), self.home, today="2026-12-10")
        self.assertIn("Keep the public API unchanged.", hermes["context"])
        codex = handle_codex(self.codex(self.outside), self.home, today="2026-12-10")
        self.assertIn("Keep the public API unchanged.", json.dumps(codex, ensure_ascii=False))

    def test_a_record_with_no_scope_serves_no_other_session(self):
        from symphron.delivery import handle_codex, handle_hermes

        self.write_config(sessions=[SESSION])
        self.assertIsNone(handle_hermes(self.hermes(self.inside, "another"), self.home))
        self.assertIsNone(handle_codex(self.codex(self.inside, "another"), self.home))


class CreatingTheRecord(Case):
    def test_init_writes_the_declaration_and_generates_the_body(self):
        before = self.body.read_bytes()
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
        ledgers = self.home / "records" / "record"
        self.assertEqual((ledgers / "body.before-items.md").read_bytes(), before)
        self.assertTrue(self.body.read_text(encoding="utf-8").startswith("<!-- Generated"))

    def test_init_reports_a_note_it_cannot_write(self):
        """The declaration is in place when its adoption note fails; the command says so
        instead of raising."""
        note = self.home / "records" / "record" / "declared.json"
        note.mkdir(parents=True)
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
        self.assertEqual(code, 1)
        self.assertIn("declared", out)

    def test_init_refuses_a_body_that_is_not_absolute(self):
        code, _ = self.run_cli("record", "init", "--body", "record.md", "--scope", str(self.inside))
        self.assertEqual(code, 1)
        self.assertFalse((self.home / "config.toml").exists())

    def test_init_refuses_a_scope_another_record_holds(self):
        self.write_config(scope=[self.root])
        before = (self.home / "config.toml").read_text(encoding="utf-8")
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
        self.assertEqual(code, 1)
        self.assertIn("overlap", out.lower())
        self.assertEqual((self.home / "config.toml").read_text(encoding="utf-8"), before)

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
        self.assertEqual(code, 1)
        self.assertIn("overlap", out.lower())


if __name__ == "__main__":
    unittest.main()


class TheRecordValue(Case):
    def test_a_record_answers_whether_it_is_in_force_on_a_day(self):
        from datetime import date

        from symphron.record import records

        self.write_config(scope=[self.inside], until="2026-12-10")
        record = records(self.home, date(2026, 12, 10))[0]
        self.assertTrue(record.in_force(date(2026, 12, 10)))
        self.assertFalse(record.in_force(date(2026, 12, 11)))
