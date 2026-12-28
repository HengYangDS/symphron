"""Install behaviour on edge inputs the third audit found: a structure it must refuse, entries it
must preserve, and files it must leave as they are."""

import hashlib
import json
import os
import shutil
import unittest
from pathlib import Path
from unittest import mock

from install_case import CLAUDE, CODEX_AGENTS, InstallCase

from symphron.install import (
    ENTRIES,
    InstallFault,
    apply,
    apply_result,
    check,
    check_result,
    entry_name,
    hermes_hooks,
    plan,
    skill_text,
    uninstall,
)
from symphron.install import install as install_module
from symphron.install import report as report_shape

OURS = "symphron hook claude-code"
TIMEOUT = 15


class HermesFlowItem(InstallCase):
    def test_a_flow_mapping_item_is_refused_not_duplicated(self):
        text = "hooks:\n  pre_llm_call:\n    - {command: 'symphron hook hermes', timeout: 15}\n"
        self.write(".hermes/config.yaml", text)
        before = (self.home / ".hermes/config.yaml").read_bytes()
        report = apply(self.home, self.state)
        hermes = next(a for a in report.agents if a.name == "hermes")
        self.assertTrue(hermes.status.startswith("refused"), hermes)
        self.assertEqual((self.home / ".hermes/config.yaml").read_bytes(), before)
        planned = next(a for a in plan(self.home).agents if a.name == "hermes")
        self.assertEqual(planned.status, "refused")

    def test_another_events_flow_item_does_not_refuse_the_file(self):
        text = (
            "hooks:\n"
            "  pre_llm_call:\n"
            "    - command: 'symphron hook hermes'\n"
            "      timeout: 15\n"
            "  other_event:\n"
            "    - {command: 'other tool'}\n"
        )
        self.write(".hermes/config.yaml", text)
        planned = next(a for a in plan(self.home).agents if a.name == "hermes")
        self.assertFalse(planned.status.startswith("refused"), planned)
        self.assertEqual(planned.entries["pre_llm_call"], "present")


class DriftAndPreservation(InstallCase):
    def test_uninstall_on_a_drifted_file_without_our_entries_writes_nothing(self):
        apply(self.home, self.state)
        self.write(CLAUDE, '{"hooks":{"Stop":[]},"zeta":1}\n')
        before = (self.home / CLAUDE).read_bytes()
        report = uninstall(self.state, self.home)
        claude = next(item for item in report.files if item.file.endswith("settings.json"))
        self.assertEqual(claude.status, "mismatch")
        self.assertEqual((self.home / CLAUDE).read_bytes(), before)

    def test_apply_keeps_an_empty_matcher_group(self):
        self.write(CLAUDE, {"hooks": {"Stop": [{"matcher": "m", "hooks": []}]}})
        apply(self.home, self.state)
        self.assertEqual(self.read(CLAUDE)["hooks"]["Stop"][0], {"matcher": "m", "hooks": []})

    def test_hooks_null_is_refused_and_the_file_left_alone(self):
        self.write(CLAUDE, {"hooks": None, "outputStyle": "kept"})
        before = (self.home / CLAUDE).read_bytes()
        planned = next(a for a in plan(self.home).agents if a.name == "claude-code")
        self.assertEqual(planned.status, "refused")
        report = apply(self.home, self.state)
        claude = next(a for a in report.agents if a.name == "claude-code")
        self.assertTrue(claude.status.startswith("refused"), claude)
        self.assertEqual((self.home / CLAUDE).read_bytes(), before)

    def test_a_declared_entry_with_an_extra_key_is_stale(self):
        document = {
            "hooks": {
                "Stop": [
                    {
                        "hooks": [
                            {
                                "type": "command",
                                "command": OURS,
                                "timeout": TIMEOUT,
                                "extra": 1,
                            }
                        ]
                    }
                ]
            }
        }
        self.write(CLAUDE, document)
        planned = next(a for a in plan(self.home).agents if a.name == "claude-code")
        self.assertEqual(planned.entries["Stop"], "stale")
        apply(self.home, self.state)
        self.assertEqual(
            self.read(CLAUDE)["hooks"]["Stop"][-1]["hooks"],
            [{"type": "command", "command": OURS, "timeout": TIMEOUT}],
        )


class StateFolder(InstallCase):
    def test_a_state_install_path_that_is_a_file_is_no_run(self):
        self.state.mkdir(parents=True)
        (self.state / "install").write_text("not a directory", encoding="utf-8")
        report = check(self.home, self.state)
        self.assertTrue(report.agents)
        with self.assertRaises(InstallFault):
            uninstall(self.state, self.home)


class ReplyFormVerdict(InstallCase):
    def test_an_absent_block_reports_both_hashes(self):
        apply(self.home, self.state)
        report = check(self.home, self.state, reply_form=self.reply())
        codex = next(a for a in report.agents if a.name == "codex")
        verdict = codex.reply_form_check
        self.assertEqual(verdict.state, "absent")
        empty = "sha256:" + hashlib.sha256(b"").hexdigest()
        self.assertEqual(verdict.block, empty)
        self.assertTrue(verdict.source.startswith("sha256:"))
        self.assertNotEqual(verdict.source, empty)


class BrokenAllowlist(InstallCase):
    def test_a_broken_allowlist_symlink_is_unreadable_not_missing(self):
        allowlist = self.home / ".hermes" / "shell-hooks-allowlist.json"
        allowlist.parent.mkdir(parents=True, exist_ok=True)
        allowlist.symlink_to("missing.json")
        text = "hooks:\n  pre_llm_call:\n    - command: 'symphron hook hermes'\n      timeout: 15\n"
        self.write(".hermes/config.yaml", text)
        report = check(self.home, self.state)
        hermes = next(a for a in report.agents if a.name == "hermes")
        self.assertEqual(
            hermes.trust["pre_llm_call"],
            "unread: shell-hooks-allowlist.json cannot be read",
        )


class CreatedFolders(InstallCase):
    def test_uninstall_removes_a_folder_the_block_created(self):
        shutil.rmtree(self.home / ".codex")
        self.write(CLAUDE, {"hooks": {}})
        apply(self.home, self.state, reply_form=self.reply())
        self.assertTrue((self.home / CODEX_AGENTS).exists())
        uninstall(self.state, self.home)
        self.assertFalse((self.home / ".codex").exists())
        self.assertFalse((self.home / ".hermes").exists())


class ConcurrentEdit(InstallCase):
    def test_apply_keeps_an_edit_made_after_the_plan_was_read(self):
        original = install_module.Inspect.agent

        def edited(inspect_self, name):
            found = original(inspect_self, name)
            if name == "claude-code":
                document = json.loads((self.home / CLAUDE).read_text(encoding="utf-8"))
                document["hooks"].setdefault("Stop", []).append(
                    {"hooks": [{"type": "command", "command": "added-later"}]}
                )
                (self.home / CLAUDE).write_text(json.dumps(document, indent=2) + "\n")
            return found

        with mock.patch.object(install_module.Inspect, "agent", edited):
            apply(self.home, self.state)
        commands = [
            entry.get("command")
            for groups in self.read(CLAUDE)["hooks"].values()
            for group in groups
            for entry in group.get("hooks", [])
        ]
        self.assertIn("added-later", commands)
        self.assertIn(OURS, commands)


class RollbackError(InstallCase):
    def test_a_failed_rollback_keeps_a_non_exception_error(self):
        with (
            mock.patch.object(install_module, "atomic_text", side_effect=KeyboardInterrupt),
            mock.patch.object(
                install_module.Run,
                "rollback",
                side_effect=InstallFault("the run could not be restored at: x"),
            ),
        ):
            with self.assertRaises(KeyboardInterrupt):
                apply(self.home, self.state)


class ShellWords(unittest.TestCase):
    def test_a_directory_change_before_a_command_names_the_command(self):
        self.assertEqual(entry_name.program("cd /tmp && API=secret tool"), "tool")

    def test_a_wrapper_prefix_names_the_wrapped_command(self):
        self.assertEqual(entry_name.program("nohup tool --flag"), "tool")


class CheckEntryWaiting(InstallCase):
    def report(self, present, entries):
        return report_shape.CheckReport(
            agents=(
                report_shape.CheckAgent(
                    name="codex", present=present, entries=entries, reply_form="absent"
                ),
            ),
            symphron="/bin/symphron",
            fix="put `symphron` on PATH",
        )

    def test_a_missing_or_stale_entry_makes_check_wait(self):
        for state in ("missing", "stale", "unreadable"):
            with self.subTest(state=state):
                report = self.report(True, {"SessionStart": state})
                self.assertEqual(check_result(report).state, "waiting")

    def test_an_absent_agent_does_not_wait_for_entries(self):
        report = self.report(False, {})
        self.assertEqual(check_result(report).state, "ok")

    def test_a_removed_entry_after_apply_makes_check_wait(self):
        apply(self.home, self.state)
        document = self.read(".codex/hooks.json")
        document["hooks"]["SessionStart"] = [
            group
            for group in document["hooks"]["SessionStart"]
            if group["hooks"][0]["command"] != "symphron hook codex"
        ]
        self.write(".codex/hooks.json", document)
        report = check(self.home, self.state)
        self.assertEqual(check_result(report).state, "waiting")


class UnreadableSkillFolder(InstallCase):
    def test_an_unsearchable_skill_folder_is_refused_alone(self):
        if os.geteuid() == 0:
            self.skipTest("permission bits do not bind root")
        folder = self.home / ".claude/skills/symphron-record"
        folder.mkdir(parents=True)
        folder.chmod(0)
        try:
            report = apply(self.home, self.state)
        finally:
            folder.chmod(0o700)
        refused = next(item for item in report.agents if item.file == str(folder / "SKILL.md"))
        self.assertTrue(refused.status.startswith("refused:"), refused.status)
        self.assertEqual(apply_result(report).state, "waiting")
        other = self.home / ".claude/skills/symphron-closeout/SKILL.md"
        self.assertEqual(other.read_text(encoding="utf-8"), skill_text("symphron-closeout"))
        codex = self.home / ".codex/skills/symphron-record/SKILL.md"
        self.assertEqual(codex.read_text(encoding="utf-8"), skill_text("symphron-record"))
        self.assertIn(OURS, json.dumps(self.read(CLAUDE)))


class ReplyFormMarkerSource(InstallCase):
    def test_check_refuses_a_reply_form_source_with_a_marker(self):
        path = self.reply(f"Speak plainly.\n{install_module.BEGIN}\n")
        with self.assertRaises(InstallFault):
            check(self.home, self.state, reply_form=path)
        path = self.reply(f"Speak plainly.\n{install_module.END}\n")
        with self.assertRaises(InstallFault):
            check(self.home, self.state, reply_form=path)


class HermesTabComment(InstallCase):
    def test_a_tab_before_a_comment_ends_a_bare_scalar(self):
        self.assertEqual(
            hermes_hooks._scalar("symphron hook hermes\t# keep", "x"),
            "symphron hook hermes",
        )
        text = (
            "hooks:\n  pre_llm_call:\n"
            "    - command: symphron hook hermes\t# keep\n      timeout: 15\n"
        )
        found = hermes_hooks.states(
            text,
            self.home / "config.yaml",
            ENTRIES["hermes"]["events"],
            OURS.replace("claude-code", "hermes"),
            TIMEOUT,
        )
        self.assertEqual(found["pre_llm_call"], "present")


class HermesMultilineScalar(InstallCase):
    def test_a_folded_command_reads_as_its_full_value(self):
        text = (
            "hooks:\n  pre_llm_call:\n"
            "    - command: symphron hook\n        hermes\n      timeout: 15\n"
        )
        found = hermes_hooks.states(
            text,
            self.home / "config.yaml",
            ENTRIES["hermes"]["events"],
            OURS.replace("claude-code", "hermes"),
            TIMEOUT,
        )
        self.assertEqual(found["pre_llm_call"], "present")


class ChatsFaultWaiting(InstallCase):
    def test_a_chats_fault_makes_check_wait(self):
        report = report_shape.CheckReport(
            chats_fault="locked",
            symphron="/bin/symphron",
            fix="put `symphron` on PATH",
        )
        result = check_result(report)
        self.assertEqual(result.state, "waiting")
        self.assertIn("Hermes chats", [field.label for field in result.fields])


class HermesPaddedDash(InstallCase):
    def test_a_padded_dash_keeps_its_key_column(self):
        text = (
            "hooks:\n  pre_llm_call:\n    -   command: symphron hook hermes\n        timeout: 15\n"
        )
        found = hermes_hooks.states(
            text,
            self.home / "config.yaml",
            ENTRIES["hermes"]["events"],
            OURS.replace("claude-code", "hermes"),
            TIMEOUT,
        )
        self.assertEqual(found["pre_llm_call"], "present")

    def test_an_own_line_dash_keeps_its_key_column(self):
        text = (
            "hooks:\n  pre_llm_call:\n"
            "    -\n        command: symphron hook hermes\n        timeout: 15\n"
        )
        found = hermes_hooks.states(
            text,
            self.home / "config.yaml",
            ENTRIES["hermes"]["events"],
            OURS.replace("claude-code", "hermes"),
            TIMEOUT,
        )
        self.assertEqual(found["pre_llm_call"], "present")


class ManifestPathConfined(InstallCase):
    def test_a_manifest_file_outside_the_install_targets_is_refused(self):
        apply(self.home, self.state)
        outside = self.home.parent / "outside.txt"
        outside.write_text("keep\n", encoding="utf-8")
        inside = self.home / ".ssh" / "config"
        inside.parent.mkdir(parents=True)
        inside.write_text("keep\n", encoding="utf-8")
        foreign = self.home.parent / "other-home" / ".codex" / "hooks.json"
        foreign.parent.mkdir(parents=True)
        foreign.write_text("keep\n", encoding="utf-8")
        run = next((self.state / "install").iterdir())
        manifest_path = run / "manifest.json"
        original = json.loads(manifest_path.read_text(encoding="utf-8"))
        for victim in (outside, inside, foreign, Path("relative/target")):
            with self.subTest(victim=str(victim)):
                manifest = json.loads(json.dumps(original))
                manifest["items"][0]["file"] = str(victim)
                manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                report = uninstall(self.state, self.home)
                self.assertTrue(
                    any(
                        item.file == str(victim) and item.status.startswith("refused:")
                        for item in report.files
                    ),
                    report.files,
                )
                if victim.is_absolute():
                    self.assertEqual(victim.read_text(encoding="utf-8"), "keep\n")
                self.assertTrue(run.exists())

    def test_a_manifest_rewritten_to_another_home_whole_is_refused(self):
        apply(self.home, self.state)
        fake = self.home.parent / "fake-home"
        fake.mkdir()
        (fake / ".claude").mkdir()
        (fake / ".claude" / "settings.json").write_text("keep\n", encoding="utf-8")
        run = next((self.state / "install").iterdir())
        manifest_path = run / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for item in manifest["items"]:
            item["file"] = item["file"].replace(str(self.home), str(fake), 1)
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        report = uninstall(self.state, self.home)
        self.assertTrue(all(item.status.startswith("refused:") for item in report.files))
        self.assertEqual((fake / ".claude" / "settings.json").read_text(encoding="utf-8"), "keep\n")
        self.assertTrue(run.exists())

    def test_a_manifest_backup_outside_its_run_is_refused(self):
        apply(self.home, self.state)
        outside = self.home.parent / "outside-backup"
        outside.write_text("keep\n", encoding="utf-8")
        run = next((self.state / "install").iterdir())
        manifest_path = run / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        item = next(entry for entry in manifest["items"] if entry.get("before"))
        item["before"] = "../../outside-backup"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        report = uninstall(self.state, self.home)
        refused = [entry for entry in report.files if entry.file == item["file"]]
        self.assertTrue(refused and refused[0].status.startswith("refused:"), report.files)
        self.assertEqual(outside.read_text(encoding="utf-8"), "keep\n")

    def test_the_uninstall_of_an_untampered_manifest_restores_everything(self):
        apply(self.home, self.state)
        report = uninstall(self.state, self.home)
        self.assertTrue(all(item.status == "restored" for item in report.files))
        self.assertEqual(self.runs(), [])


class CrlfDriftedBlock(InstallCase):
    def test_removing_a_drifted_block_keeps_crlf_endings(self):
        begin, end = install_module.BEGIN, install_module.END
        text = f"head\r\n{begin}\nbody\n{end}\r\ntail\r\n"
        self.assertEqual(install_module._without_block(text), "head\r\ntail\r\n")

    def test_crlf_inside_the_block_does_not_change_an_lf_file(self):
        begin, end = install_module.BEGIN, install_module.END
        text = f"head\n{begin}\nline1\r\nline2\n{end}\ntail\n"
        self.assertEqual(install_module._without_block(text), "head\ntail\n")

    def test_a_crlf_file_stays_crlf_after_a_drifted_uninstall(self):
        apply(self.home, self.state, reply_form=self.reply("Speak plainly.\n"))
        path = self.home / CODEX_AGENTS
        path.write_bytes(path.read_bytes() + b"\r\nMore\r\n")
        uninstall(self.state, self.home)
        self.assertNotIn(b"\n", path.read_bytes().replace(b"\r\n", b""))


class MalformedManifestFolders(InstallCase):
    def test_malformed_folders_do_not_stop_the_rest_of_the_uninstall(self):
        apply(self.home, self.state)
        run = next((self.state / "install").iterdir())
        manifest_path = run / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["items"][0]["folders"] = [123]
        manifest["items"][1]["folders"] = "not-a-list"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        report = uninstall(self.state, self.home)
        self.assertTrue(all(item.status == "restored" for item in report.files), report.files)
        self.assertEqual(self.runs(), [])

    def test_a_folder_that_is_not_a_parent_of_an_item_is_kept(self):
        apply(self.home, self.state)
        empty = self.home.parent / "empty-folder"
        empty.mkdir()
        run = next((self.state / "install").iterdir())
        manifest_path = run / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["items"][0]["folders"] = [str(empty)]
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        uninstall(self.state, self.home)
        self.assertTrue(empty.exists())


class BrokenBlockWithoutSource(InstallCase):
    def test_a_broken_block_is_reported_without_a_source(self):
        self.write(CODEX_AGENTS, f"{install_module.BEGIN}\nno end\n")
        report = check(self.home, self.state)
        codex = next(agent for agent in report.agents if agent.name == "codex")
        verdict = codex.reply_form_check
        self.assertEqual(verdict.state, "not verified")
        self.assertIn("do not pair", verdict.fix or "")
        self.assertNotIn("--reply-form", verdict.fix or "")

    def test_an_unreadable_block_is_reported_without_a_source(self):
        if os.geteuid() == 0:
            self.skipTest("permission bits do not bind root")
        path = self.write(CODEX_AGENTS, "text\n")
        path.chmod(0)
        try:
            report = check(self.home, self.state)
        finally:
            path.chmod(0o600)
        codex = next(agent for agent in report.agents if agent.name == "codex")
        verdict = codex.reply_form_check
        self.assertEqual(verdict.state, "not verified")
        self.assertIn("cannot be read", verdict.fix or "")
        self.assertNotIn("--reply-form", verdict.fix or "")


if __name__ == "__main__":
    unittest.main()
