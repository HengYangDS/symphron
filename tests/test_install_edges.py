"""Install behaviour on edge inputs the third audit found: a structure it must refuse, entries it
must preserve, and files it must leave as they are."""

import hashlib
import json
import shutil
import unittest
from unittest import mock

from install_case import CLAUDE, CODEX_AGENTS, InstallCase

from symphron.install import InstallFault, apply, check, entry_name, plan, uninstall
from symphron.install import install as install_module

OURS = "symphron hook claude-code"
TIMEOUT = 15


class HermesFlowItem(InstallCase):
    def test_a_flow_mapping_item_is_refused_not_duplicated(self):
        text = "hooks:\n  pre_llm_call:\n    - {command: 'symphron hook hermes', timeout: 15}\n"
        self.write(".hermes/config.yaml", text)
        before = (self.home / ".hermes/config.yaml").read_bytes()
        report = apply(self.home, self.state)
        hermes = next(a for a in report["agents"] if a["name"] == "hermes")
        self.assertTrue(hermes["status"].startswith("refused"), hermes)
        self.assertEqual((self.home / ".hermes/config.yaml").read_bytes(), before)
        planned = next(a for a in plan(self.home)["agents"] if a["name"] == "hermes")
        self.assertEqual(planned["status"], "refused")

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
        planned = next(a for a in plan(self.home)["agents"] if a["name"] == "hermes")
        self.assertFalse(planned["status"].startswith("refused"), planned)
        self.assertEqual(planned["entries"]["pre_llm_call"], "present")


class DriftAndPreservation(InstallCase):
    def test_uninstall_on_a_drifted_file_without_our_entries_writes_nothing(self):
        apply(self.home, self.state)
        self.write(CLAUDE, '{"hooks":{"Stop":[]},"zeta":1}\n')
        before = (self.home / CLAUDE).read_bytes()
        report = uninstall(self.state)
        claude = next(item for item in report["files"] if item["file"].endswith("settings.json"))
        self.assertEqual(claude["status"], "mismatch")
        self.assertEqual((self.home / CLAUDE).read_bytes(), before)

    def test_apply_keeps_an_empty_matcher_group(self):
        self.write(CLAUDE, {"hooks": {"Stop": [{"matcher": "m", "hooks": []}]}})
        apply(self.home, self.state)
        self.assertEqual(self.read(CLAUDE)["hooks"]["Stop"][0], {"matcher": "m", "hooks": []})

    def test_hooks_null_is_refused_and_the_file_left_alone(self):
        self.write(CLAUDE, {"hooks": None, "outputStyle": "kept"})
        before = (self.home / CLAUDE).read_bytes()
        planned = next(a for a in plan(self.home)["agents"] if a["name"] == "claude-code")
        self.assertEqual(planned["status"], "refused")
        report = apply(self.home, self.state)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertTrue(claude["status"].startswith("refused"), claude)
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
        planned = next(a for a in plan(self.home)["agents"] if a["name"] == "claude-code")
        self.assertEqual(planned["entries"]["Stop"], "stale")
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
        self.assertIn("agents", report)
        with self.assertRaises(InstallFault):
            uninstall(self.state)


class ReplyFormVerdict(InstallCase):
    def test_an_absent_block_reports_both_hashes(self):
        apply(self.home, self.state)
        report = check(self.home, self.state, reply_form=self.reply())
        codex = next(a for a in report["agents"] if a["name"] == "codex")
        verdict = codex["reply_form_check"]
        self.assertEqual(verdict["state"], "absent")
        empty = "sha256:" + hashlib.sha256(b"").hexdigest()
        self.assertEqual(verdict["block"], empty)
        self.assertTrue(verdict["source"].startswith("sha256:"))
        self.assertNotEqual(verdict["source"], empty)


class BrokenAllowlist(InstallCase):
    def test_a_broken_allowlist_symlink_is_unreadable_not_missing(self):
        allowlist = self.home / ".hermes" / "shell-hooks-allowlist.json"
        allowlist.parent.mkdir(parents=True, exist_ok=True)
        allowlist.symlink_to("missing.json")
        text = "hooks:\n  pre_llm_call:\n    - command: 'symphron hook hermes'\n      timeout: 15\n"
        self.write(".hermes/config.yaml", text)
        report = check(self.home, self.state)
        hermes = next(a for a in report["agents"] if a["name"] == "hermes")
        self.assertEqual(
            hermes["trust"]["pre_llm_call"],
            "unread: shell-hooks-allowlist.json cannot be read",
        )


class CreatedFolders(InstallCase):
    def test_uninstall_removes_a_folder_the_block_created(self):
        shutil.rmtree(self.home / ".codex")
        self.write(CLAUDE, {"hooks": {}})
        apply(self.home, self.state, reply_form=self.reply())
        self.assertTrue((self.home / CODEX_AGENTS).exists())
        uninstall(self.state)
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


if __name__ == "__main__":
    unittest.main()
