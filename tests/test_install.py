"""The install command: plan, apply, uninstall and check over invented configuration files."""

import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from symphron.cli import main
from symphron.install import InstallFault, apply, check, plan, uninstall

CLAUDE = ".claude/settings.json"
CODEX_HOOKS = ".codex/hooks.json"
CODEX_AGENTS = ".codex/AGENTS.md"
HERMES_SOUL = ".hermes/SOUL.md"
REPLY = "Speak in the person's own reply form.\n"


class Install(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.home = Path(self.folder.name) / "home"
        self.state = Path(self.folder.name) / "state"
        self.home.mkdir()
        self.write(
            CLAUDE,
            {
                "outputStyle": "kept",
                "hooks": {
                    "UserPromptSubmit": [
                        {"hooks": [{"type": "command", "command": "other-tool prompt"}]}
                    ],
                    "PreToolUse": [{"hooks": [{"type": "command", "command": "other-tool tool"}]}],
                },
            },
        )
        self.write(
            CODEX_HOOKS,
            {
                "hooks": {
                    "SessionStart": [
                        {"hooks": [{"type": "command", "command": "other-tool start"}]}
                    ]
                }
            },
        )

    def tearDown(self):
        self.folder.cleanup()

    def write(self, relative, value):
        path = self.home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        text = value if isinstance(value, str) else json.dumps(value, indent=2) + "\n"
        path.write_text(text, encoding="utf-8")
        return path

    def read(self, relative):
        return json.loads((self.home / relative).read_text(encoding="utf-8"))

    def digest(self, relative):
        return hashlib.sha256((self.home / relative).read_bytes()).hexdigest()

    def commands(self, relative, event):
        return [
            entry["command"]
            for group in self.read(relative)["hooks"].get(event, [])
            for entry in group.get("hooks", [])
        ]

    def reply(self, text=REPLY):
        path = Path(self.folder.name) / "reply.md"
        path.write_text(text, encoding="utf-8")
        return path

    def runs(self):
        root = self.state / "install"
        return sorted(path.name for path in root.iterdir()) if root.exists() else []

    # The plan.

    def test_the_plan_changes_nothing_and_names_each_agent(self):
        before = self.digest(CLAUDE), self.digest(CODEX_HOOKS)
        report = plan(self.home, self.state)
        self.assertEqual((self.digest(CLAUDE), self.digest(CODEX_HOOKS)), before)
        names = [agent["name"] for agent in report["agents"]]
        self.assertEqual(names, ["claude-code", "codex", "hermes"])

    def test_the_plan_reports_an_absent_agent(self):
        report = plan(self.home, self.state)
        hermes = next(a for a in report["agents"] if a["name"] == "hermes")
        self.assertFalse(hermes["present"])

    def test_the_plan_names_the_carriers_a_reply_form_would_touch(self):
        report = plan(self.home, self.state, reply_form=self.reply())
        states = {agent["name"]: agent["reply_form"] for agent in report["agents"]}
        self.assertEqual(states["codex"], "would create")
        self.assertEqual(states["hermes"], "would create")

    def test_the_plan_refuses_a_reply_form_that_cannot_be_read(self):
        missing = Path(self.folder.name) / "missing.md"
        with self.assertRaises(InstallFault):
            plan(self.home, self.state, reply_form=missing)
        self.assertFalse((self.home / CODEX_AGENTS).exists())

    def test_the_plan_reports_a_refused_hooks_file_as_unknown(self):
        self.write(CODEX_HOOKS, "{not json")
        report = plan(self.home, self.state)
        codex = next(a for a in report["agents"] if a["name"] == "codex")
        self.assertEqual(set(codex["entries"].values()), {"unknown"})

    # The apply.

    def test_the_apply_adds_entries_beside_other_tools(self):
        before = self.read(CLAUDE)["hooks"]["PreToolUse"]
        apply(self.home, self.state)
        self.assertIn("symphron hook claude-code", self.commands(CLAUDE, "UserPromptSubmit"))
        self.assertIn("other-tool prompt", self.commands(CLAUDE, "UserPromptSubmit"))
        self.assertEqual(self.read(CLAUDE)["outputStyle"], "kept")
        self.assertEqual(self.read(CLAUDE)["hooks"]["PreToolUse"], before)
        self.assertIn("symphron hook codex", self.commands(CODEX_HOOKS, "UserPromptSubmit"))

    def test_the_apply_creates_a_hooks_key_that_is_absent(self):
        self.write(CLAUDE, {"model": "kept"})
        apply(self.home, self.state)
        self.assertIn("symphron hook claude-code", self.commands(CLAUDE, "UserPromptSubmit"))
        self.assertEqual(self.read(CLAUDE)["model"], "kept")

    def test_the_apply_writes_each_event_once(self):
        apply(self.home, self.state)
        apply(self.home, self.state)
        for event in ("UserPromptSubmit", "SessionStart", "Stop"):
            self.assertEqual(
                self.commands(CLAUDE, event).count("symphron hook claude-code"), 1, event
            )

    def test_an_entry_under_an_older_matcher_is_reported_and_replaced(self):
        document = self.read(CLAUDE)
        document["hooks"]["SessionStart"] = [
            {
                "matcher": "resume|compact",
                "hooks": [
                    {"type": "command", "command": "symphron hook claude-code", "timeout": 10}
                ],
            }
        ]
        self.write(CLAUDE, document)
        report = plan(self.home, self.state)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertEqual(claude["entries"]["SessionStart"], "stale")
        apply(self.home, self.state)
        groups = [
            group
            for group in self.read(CLAUDE)["hooks"]["SessionStart"]
            if any(
                entry.get("command") == "symphron hook claude-code"
                for entry in group.get("hooks", [])
            )
        ]
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["matcher"], "startup|resume|compact|fork")

    def test_the_apply_keeps_the_file_mode(self):
        path = self.home / CLAUDE
        path.chmod(0o600)
        apply(self.home, self.state)
        self.assertEqual(path.stat().st_mode & 0o7777, 0o600)

    def test_the_apply_keeps_a_symbolic_link(self):
        target = Path(self.folder.name) / "dotfiles" / "settings.json"
        target.parent.mkdir()
        target.write_text((self.home / CLAUDE).read_text(encoding="utf-8"), encoding="utf-8")
        (self.home / CLAUDE).unlink()
        (self.home / CLAUDE).symlink_to(target)
        apply(self.home, self.state)
        self.assertTrue((self.home / CLAUDE).is_symlink())
        self.assertIn("symphron hook claude-code", target.read_text(encoding="utf-8"))

    def test_a_configuration_that_cannot_be_read_is_named_and_the_rest_still_written(self):
        self.write(CODEX_HOOKS, "{not json\n")
        report = apply(self.home, self.state)
        codex = next(a for a in report["agents"] if a["name"] == "codex")
        self.assertIn("refused", codex["status"])
        self.assertIn("symphron hook claude-code", self.commands(CLAUDE, "UserPromptSubmit"))

    def test_a_configuration_that_is_not_utf8_is_refused(self):
        (self.home / CLAUDE).write_bytes(b"\xff\xfe{}")
        report = apply(self.home, self.state)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertIn("refused", claude["status"])
        self.assertEqual((self.home / CLAUDE).read_bytes(), b"\xff\xfe{}")

    def test_a_configuration_past_the_depth_limit_is_refused(self):
        document = '{"hooks": {}, "deep": ' + "[" * 1000 + "0" + "]" * 1000 + "}"
        (self.home / CLAUDE).write_text(document, encoding="utf-8")

        report = apply(self.home, self.state)

        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertIn("refused", claude["status"])

    def test_a_failed_run_restores_every_file(self):
        directory = self.home / ".codex"
        before = (self.digest(CLAUDE), self.digest(CODEX_HOOKS))
        directory.chmod(0o555)
        try:
            with self.assertRaises(InstallFault):
                apply(self.home, self.state)
        finally:
            directory.chmod(0o755)
        self.assertEqual((self.digest(CLAUDE), self.digest(CODEX_HOOKS)), before)
        self.assertEqual(self.runs(), [])

    def test_a_failure_while_writing_a_block_restores_every_file(self):
        hermes = self.home / ".hermes"
        hermes.mkdir()
        before = (
            self.digest(CLAUDE),
            self.digest(CODEX_HOOKS),
            (self.home / CODEX_AGENTS).exists(),
        )
        hermes.chmod(0o555)
        try:
            with self.assertRaises(InstallFault):
                apply(self.home, self.state, reply_form=self.reply())
        finally:
            hermes.chmod(0o755)
        self.assertEqual(
            (
                self.digest(CLAUDE),
                self.digest(CODEX_HOOKS),
                (self.home / CODEX_AGENTS).exists(),
            ),
            before,
        )
        self.assertEqual(self.runs(), [])

    def test_the_reply_form_is_one_block_in_the_carriers_that_hold_text(self):
        apply(self.home, self.state, reply_form=self.reply())
        for relative in (CODEX_AGENTS, HERMES_SOUL):
            text = (self.home / relative).read_text(encoding="utf-8")
            self.assertIn(REPLY.strip(), text)
            self.assertEqual(text.count("symphron:reply-form:begin"), 1)

    def test_the_reply_form_block_is_replaced_in_place(self):
        apply(self.home, self.state, reply_form=self.reply())
        apply(self.home, self.state, reply_form=self.reply("A second reply form.\n"))
        text = (self.home / CODEX_AGENTS).read_text(encoding="utf-8")
        self.assertIn("A second reply form.", text)
        self.assertNotIn(REPLY.strip(), text)
        self.assertEqual(text.count("symphron:reply-form:begin"), 1)

    def test_a_marker_inside_the_reply_form_is_refused(self):
        with self.assertRaises(InstallFault):
            apply(
                self.home,
                self.state,
                reply_form=self.reply("x\n<!-- symphron:reply-form:begin -->\n"),
            )

    def test_a_broken_block_is_refused_and_changes_nothing(self):
        broken = self.write(CODEX_AGENTS, "<!-- symphron:reply-form:begin -->\nno end\n")
        before = broken.read_bytes()
        report = apply(self.home, self.state, reply_form=self.reply())
        codex = [a for a in report["agents"] if a["file"] == str(broken)]
        self.assertIn("refused", codex[0]["status"])
        self.assertEqual(broken.read_bytes(), before)

    def test_no_block_is_written_without_a_reply_form_file(self):
        apply(self.home, self.state)
        self.assertFalse((self.home / HERMES_SOUL).exists())
        self.assertFalse((self.home / CODEX_AGENTS).exists())

    # The uninstall.

    def test_the_uninstall_restores_the_recorded_hashes(self):
        before = self.digest(CLAUDE), self.digest(CODEX_HOOKS)
        apply(self.home, self.state)
        report = uninstall(self.state)
        self.assertEqual((self.digest(CLAUDE), self.digest(CODEX_HOOKS)), before)
        self.assertTrue(all(item["status"] == "restored" for item in report["files"]))
        self.assertEqual(self.runs(), [])

    def test_the_uninstall_removes_the_blocks_and_the_files_it_created(self):
        apply(self.home, self.state, reply_form=self.reply())
        uninstall(self.state)
        self.assertFalse((self.home / CODEX_AGENTS).exists())
        self.assertFalse((self.home / HERMES_SOUL).exists())

    def test_the_uninstall_restores_crlf_bytes_exactly(self):
        text = (self.home / CLAUDE).read_text(encoding="utf-8").replace("\n", "\r\n")
        (self.home / CLAUDE).write_bytes(text.encode("utf-8"))
        before = self.digest(CLAUDE)
        apply(self.home, self.state)
        uninstall(self.state)
        self.assertEqual(self.digest(CLAUDE), before)

    def test_the_uninstall_reports_a_file_changed_after_installation(self):
        apply(self.home, self.state)
        changed = self.read(CLAUDE)
        changed["outputStyle"] = "someone-else"
        self.write(CLAUDE, changed)
        report = uninstall(self.state)
        claude = next(item for item in report["files"] if item["file"].endswith("settings.json"))
        self.assertEqual(claude["status"], "mismatch")
        self.assertEqual(self.read(CLAUDE)["outputStyle"], "someone-else")
        self.assertEqual(len(self.runs()), 1)

    def test_the_uninstall_reports_an_interrupted_run_and_keeps_it(self):
        dead = self.state / "install" / "20260101T000000Z-1"
        dead.mkdir(parents=True)
        apply(self.home, self.state)
        report = uninstall(self.state)
        self.assertTrue(any("interrupted" in item["status"] for item in report["files"]))
        self.assertEqual(self.runs(), ["20260101T000000Z-1"])

    # The check.

    def test_the_check_reports_a_completed_installation(self):
        apply(self.home, self.state, reply_form=self.reply())
        report = check(self.home, self.state)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertTrue(claude["present"])
        self.assertTrue(all(state == "present" for state in claude["entries"].values()))
        self.assertEqual(claude["output_style"], "kept")
        codex = next(a for a in report["agents"] if a["name"] == "codex")
        self.assertTrue(all(state == "present" for state in codex["entries"].values()))
        self.assertEqual(codex["reply_form"], "present")

    def test_the_check_names_a_missing_command(self):
        apply(self.home, self.state)
        with mock.patch("symphron.install.install.shutil.which", return_value=None):
            report = check(self.home, self.state)
        self.assertIsNone(report["command"])
        self.assertIn("PATH", report["fix"])

    def test_the_check_lists_an_unreleased_run_and_an_interrupted_one(self):
        apply(self.home, self.state)
        (self.state / "install" / "20260101T000000Z-1").mkdir(parents=True)
        report = check(self.home, self.state)
        manifests = {run["name"]: run["manifest"] for run in report["runs"]}
        self.assertEqual(len(manifests), 2)
        self.assertFalse(manifests["20260101T000000Z-1"])

    def test_the_check_names_the_folder_the_records_are_read_from(self):
        apply(self.home, self.state)
        report = check(self.home, self.state)
        self.assertEqual(report["records_home"], str(self.state))

    def test_the_check_names_the_hermes_gateway_as_the_process_that_runs_its_hooks(self):
        apply(self.home, self.state)
        report = check(self.home, self.state)
        hermes = next(a for a in report["agents"] if a["name"] == "hermes")
        self.assertEqual(hermes["hook_host"], "gateway")
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertNotIn("hook_host", claude)

    def test_the_check_names_the_hermes_gateway_even_when_its_entries_are_absent(self):
        report = check(self.home / "nothing-here", self.state)
        hermes = next(a for a in report["agents"] if a["name"] == "hermes")
        self.assertEqual(hermes["hook_host"], "gateway")
        self.assertFalse(hermes["present"])

    # The records and the other writers.

    def declare(self, until="2099-12-31"):
        path = Path(self.folder.name) / "invented.md"
        path.write_text(
            "### D-1 · decision · active\n\n- Words: 「Keep the public API unchanged.」\n",
            encoding="utf-8",
        )
        (self.state / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{path}"\n'
            f'scope = ["{self.home}"]\nuntil = "{until}"\n',
            encoding="utf-8",
        )

    def test_the_check_reports_a_record_in_force(self):
        apply(self.home, self.state)
        self.declare()
        report = check(self.home, self.state)
        named = report["records"]
        self.assertEqual([record["name"] for record in named], ["invented"])
        self.assertEqual(named[0]["expiry"], "in force")

    def test_the_check_names_an_expired_record(self):
        apply(self.home, self.state)
        self.declare(until="2020-01-01")
        report = check(self.home, self.state)
        self.assertEqual(report["records"][0]["expiry"], "expired")

    def test_a_machine_with_entries_and_no_record_is_a_fault(self):
        apply(self.home, self.state)
        report = check(self.home, self.state)
        self.assertEqual(report["records"], [])
        self.assertIn("symphron record init", report["record_fix"])

    def test_the_check_reports_a_record_whose_body_is_gone(self):
        apply(self.home, self.state)
        self.declare()
        body = Path(self.folder.name) / "invented.md"
        body.unlink()
        report = check(self.home, self.state)
        self.assertEqual(report["records"][0]["name"], "invented")
        self.assertIn("cannot be read", report["records"][0]["fault"])

    def test_a_machine_with_no_entries_and_no_record_is_no_fault(self):
        report = check(self.home / "nothing-here", self.state)
        self.assertNotIn("record_fix", report)

    def test_a_record_with_no_scope_is_reported_by_the_check(self):
        """A hand-written record that names its sessions and no scope still reads as one record:
        the check reports what `record status` reports, whatever the record is held by."""
        apply(self.home, self.state)
        path = Path(self.folder.name) / "invented.md"
        path.write_text(
            "### D-1 · decision · active\n\n- Words: 「Keep the public API unchanged.」\n",
            encoding="utf-8",
        )
        (self.state / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{path}"\n'
            'sessions = ["invented-session"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        report = check(self.home, self.state)
        self.assertEqual([record["name"] for record in report["records"]], ["invented"])
        self.assertEqual(report["records"][0]["scope"], [])
        self.assertEqual(report["records"][0]["sessions"], ["invented-session"])

    def test_the_check_names_another_tool_at_the_same_event(self):
        apply(self.home, self.state)
        before = self.digest(CLAUDE)
        report = check(self.home, self.state)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertEqual(claude["other_entries"]["UserPromptSubmit"], "other-tool")
        self.assertEqual(claude["other_entries"]["PreToolUse"], "other-tool")
        self.assertEqual(self.digest(CLAUDE), before)

    def test_the_check_names_another_tool_in_hermes_hooks(self):
        self.write(
            ".hermes/config.yaml",
            "hooks:\n  pre_llm_call:\n    - command: 'symphron hook hermes'\n"
            "    - command: 'other-tool think'\n",
        )
        report = check(self.home, self.state)
        hermes = next(a for a in report["agents"] if a["name"] == "hermes")
        self.assertEqual(hermes["other_entries"]["pre_llm_call"], "other-tool")

    def test_the_check_names_a_long_entry_by_its_program_only(self):
        path = self.home / CLAUDE
        document = self.read(CLAUDE)
        document["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"] = (
            "/opt/bin/some-hook --payload " + "x" * 4000
        )
        path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
        report = check(self.home, self.state)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertEqual(claude["other_entries"]["UserPromptSubmit"], "some-hook")
        self.assertNotIn("xxxx", json.dumps(report))

    # The reply form.

    def test_the_check_compares_the_block_with_its_source(self):
        apply(self.home, self.state, reply_form=self.reply())
        report = check(self.home, self.state, reply_form=self.reply())
        codex = next(a for a in report["agents"] if a["name"] == "codex")
        self.assertEqual(codex["reply_form_check"]["state"], "matching")

    def test_the_check_reports_a_source_changed_after_the_apply(self):
        apply(self.home, self.state, reply_form=self.reply())
        changed = self.reply("Speak differently.\n")
        report = check(self.home, self.state, reply_form=changed)
        codex = next(a for a in report["agents"] if a["name"] == "codex")
        verdict = codex["reply_form_check"]
        self.assertEqual(verdict["state"], "different")
        self.assertNotEqual(verdict["source"], verdict["block"])

    def test_a_reply_form_source_that_cannot_be_read_is_not_verified(self):
        """A source the check cannot read makes every comparison "not verified", never a failure;
        Claude Code's carrier stays unverified for its own reason, the output style it does not
        write, so only the carriers that hold a block name the source in their fix."""
        apply(self.home, self.state)
        unreadable = Path(self.folder.name) / "unreadable.md"
        unreadable.write_bytes(b"\xff\xfe")
        report = check(self.home, self.state, reply_form=unreadable)
        verdicts = {
            agent["name"]: agent["reply_form_check"]
            for agent in report["agents"]
            if "reply_form_check" in agent
        }
        self.assertEqual(set(verdicts), {"claude-code", "codex", "hermes"})
        for name, verdict in verdicts.items():
            self.assertEqual(verdict["state"], "not verified", name)
        for name in ("codex", "hermes"):
            self.assertIn(str(unreadable), verdicts[name]["fix"], name)

    def test_the_check_reports_claude_codes_carrier_as_not_verified(self):
        apply(self.home, self.state, reply_form=self.reply())
        report = check(self.home, self.state)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertEqual(claude["reply_form_check"]["state"], "not verified")
        self.assertIn("output style", claude["reply_form_check"]["fix"])

    def test_the_check_compares_a_named_output_style(self):
        apply(self.home, self.state, reply_form=self.reply())
        style = Path(self.folder.name) / "style.md"
        style.write_text(REPLY, encoding="utf-8")
        report = check(self.home, self.state, reply_form=self.reply(), output_style=style)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertEqual(claude["reply_form_check"]["state"], "matching")

    def test_an_output_style_that_cannot_be_read_is_not_verified(self):
        apply(self.home, self.state, reply_form=self.reply())
        style = Path(self.folder.name) / "style.md"
        style.write_bytes(b"\xff\xfe")
        report = check(self.home, self.state, reply_form=self.reply(), output_style=style)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertEqual(claude["reply_form_check"]["state"], "not verified")
        self.assertIn(str(style), claude["reply_form_check"]["file"])

    def test_the_check_reports_a_named_output_style_that_differs(self):
        apply(self.home, self.state, reply_form=self.reply())
        style = Path(self.folder.name) / "style.md"
        style.write_text("Something else.\n", encoding="utf-8")
        report = check(self.home, self.state, reply_form=self.reply(), output_style=style)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        verdict = claude["reply_form_check"]
        self.assertEqual(verdict["state"], "different")
        self.assertEqual(verdict["file"], str(style))

    # The command.

    def test_the_command_reads_a_plan_from_its_arguments(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["install", "--json"]), 0)
        report = json.loads(out.getvalue())
        self.assertEqual(
            [agent["name"] for agent in report["agents"]], ["claude-code", "codex", "hermes"]
        )

    def test_the_command_refuses_two_operations(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["install", "--apply", "--uninstall"]), 2)

    def test_the_command_refuses_a_reply_form_that_is_another_flag(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["install", "--reply-form", "--apply"]), 2)

    def test_the_check_prints_the_folder_and_the_hermes_gateway(self):
        apply(self.home, self.state)
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.state)}),
            mock.patch("symphron.cli.Path.home", return_value=self.home),
            redirect_stdout(out),
        ):
            self.assertEqual(main(["install", "--check"]), 0)
        text = out.getvalue()
        self.assertIn(f"records: {self.state}", text)
        self.assertIn("no record is in force", text)
        self.assertIn("whose environment selects the records folder", text)

    def test_the_check_prints_a_configuration_fault_instead_of_failing(self):
        apply(self.home, self.state)
        (self.state / "config.toml").write_text("not: [valid toml\n", encoding="utf-8")
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.state)}),
            mock.patch("symphron.cli.Path.home", return_value=self.home),
            redirect_stdout(out),
        ):
            self.assertEqual(main(["install", "--check"]), 0)
        text = out.getvalue()
        self.assertIn("is not valid TOML", text)
        self.assertNotIn("Traceback", text)


if __name__ == "__main__":
    unittest.main()
