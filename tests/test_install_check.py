"""The install command's check over invented configuration files: the agents, the record in
force, the other writers and the reply form."""

import hashlib
import json
import unittest
from pathlib import Path
from unittest import mock

from install_case import CLAUDE, CODEX_AGENTS, HERMES_SOUL, REPLY, InstallCase

from symphron.install import apply, block_body, check
from symphron.record import Ledgers, adopt


class Check(InstallCase):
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
        self.assertIsNone(report["symphron"])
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
        hosts = {a["name"]: a["hook_host"] for a in report["agents"] if "hook_host" in a}
        self.assertEqual(hosts, {"hermes": "gateway"})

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
        adopt(Ledgers(self.state / "records" / "invented"), path, "2026-12-19T08:00:00Z")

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
        self.assertEqual(
            set(report), {"agents", "chats", "fix", "records", "records_home", "runs", "symphron"}
        )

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
        self.assertEqual(
            claude["other_entries"], {"UserPromptSubmit": "some-hook", "PreToolUse": "other-tool"}
        )
        # boundary: no value from another tool's command reaches any field of the report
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
        self.assertEqual(
            (verdict["source"], verdict["block"]),
            (
                "sha256:" + hashlib.sha256(block_body("Speak differently.").encode()).hexdigest(),
                "sha256:" + hashlib.sha256(block_body(REPLY).encode()).hexdigest(),
            ),
        )

    def test_a_block_without_the_convention_differs_from_its_source(self):
        apply(self.home, self.state, reply_form=self.reply())
        (self.home / CODEX_AGENTS).write_text(
            "<!-- symphron:reply-form:begin -->\n"
            f"{REPLY.strip()}\n"
            "<!-- symphron:reply-form:end -->\n",
            encoding="utf-8",
        )
        report = check(self.home, self.state, reply_form=self.reply())
        codex = next(a for a in report["agents"] if a["name"] == "codex")
        self.assertEqual(codex["reply_form_check"]["state"], "different")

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
        style.write_text(block_body(REPLY), encoding="utf-8")
        report = check(self.home, self.state, reply_form=self.reply(), output_style=style)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertEqual(claude["reply_form_check"]["state"], "matching")

    def test_an_output_style_without_the_convention_differs_from_its_source(self):
        apply(self.home, self.state, reply_form=self.reply())
        style = Path(self.folder.name) / "style.md"
        style.write_text(REPLY, encoding="utf-8")
        report = check(self.home, self.state, reply_form=self.reply(), output_style=style)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertEqual(claude["reply_form_check"]["state"], "different")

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

    def test_the_check_says_a_named_reply_form_does_not_exist(self):
        apply(self.home, self.state)
        missing = Path(self.folder.name) / "missing.md"
        report = check(self.home, self.state, reply_form=missing)
        codex = next(a for a in report["agents"] if a["name"] == "codex")
        verdict = codex["reply_form_check"]
        self.assertEqual(verdict["state"], "not verified")
        self.assertEqual(
            verdict["fix"],
            f"the file {missing} does not exist; name an existing file with `--reply-form`",
        )

    def test_an_output_style_that_does_not_exist_says_so(self):
        apply(self.home, self.state, reply_form=self.reply())
        missing = Path(self.folder.name) / "no-style.md"
        report = check(self.home, self.state, reply_form=self.reply(), output_style=missing)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        verdict = claude["reply_form_check"]
        self.assertEqual(verdict["state"], "not verified")
        self.assertIn(f"the file {missing} does not exist", verdict["fix"])

    def test_a_broken_block_is_not_verified_and_names_the_file(self):
        apply(self.home, self.state)
        broken = self.write(CODEX_AGENTS, "<!-- symphron:reply-form:begin -->\nno end\n")
        report = check(self.home, self.state, reply_form=self.reply())
        codex = next(a for a in report["agents"] if a["name"] == "codex")
        self.assertEqual(codex["reply_form"], "broken")
        verdict = codex["reply_form_check"]
        self.assertEqual(verdict["state"], "not verified")
        self.assertIn(str(broken), verdict["fix"])

    def test_an_unreadable_carrier_is_not_verified_and_names_the_file(self):
        apply(self.home, self.state, reply_form=self.reply())
        (self.home / HERMES_SOUL).write_bytes(b"\xff\xfe")
        report = check(self.home, self.state, reply_form=self.reply())
        hermes = next(a for a in report["agents"] if a["name"] == "hermes")
        self.assertEqual(hermes["reply_form"], "unreadable")
        verdict = hermes["reply_form_check"]
        self.assertEqual(verdict["state"], "not verified")
        self.assertIn(str(self.home / HERMES_SOUL), verdict["fix"])

    def test_a_source_that_is_a_directory_is_not_verified_and_says_it_cannot_be_read(self):
        apply(self.home, self.state, reply_form=self.reply())
        folder = Path(self.folder.name) / "source-dir"
        folder.mkdir()
        report = check(self.home, self.state, reply_form=folder)
        codex = next(a for a in report["agents"] if a["name"] == "codex")
        verdict = codex["reply_form_check"]
        self.assertEqual(verdict["state"], "not verified")
        self.assertEqual(
            verdict["fix"], f"the file {folder} cannot be read; compare the block with it by hand"
        )
        styled = check(self.home, self.state, reply_form=self.reply(), output_style=folder)
        claude = next(a for a in styled["agents"] if a["name"] == "claude-code")
        self.assertEqual(
            claude["reply_form_check"]["fix"],
            f"the file {folder} cannot be read; compare it by hand with the reply form",
        )

    def test_a_matching_output_style_has_the_same_source_and_block_digests(self):
        apply(self.home, self.state, reply_form=self.reply())
        style = Path(self.folder.name) / "style.md"
        style.write_text(block_body(REPLY), encoding="utf-8")
        report = check(self.home, self.state, reply_form=self.reply(), output_style=style)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        verdict = claude["reply_form_check"]
        self.assertEqual(verdict["state"], "matching")
        self.assertEqual(verdict["source"], verdict["block"])

    def test_the_check_reads_each_carrier_once(self):
        apply(self.home, self.state, reply_form=self.reply())
        original = Path.read_bytes
        counts = {}

        def counting(path):
            counts[path] = counts.get(path, 0) + 1
            return original(path)

        with mock.patch.object(Path, "read_bytes", counting):
            check(self.home, self.state, reply_form=self.reply())
        for relative in (".codex/AGENTS.md", ".hermes/SOUL.md"):
            self.assertEqual(counts.get(self.home / relative), 1)


if __name__ == "__main__":
    unittest.main()
