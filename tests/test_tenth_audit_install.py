"""Regression tests for the tenth audit's install findings."""

import tempfile
import unittest
from pathlib import Path

from install_case import CODEX_AGENTS, HERMES_SOUL, InstallCase

from symphron.install import InstallFault, apply, check, entry_name, install_run, uninstall


class ParentLinkMovedAfterApply(InstallCase):
    def test_uninstall_leaves_a_file_under_a_parent_directory_linked_after_apply(self):
        apply(self.home, self.state, reply_form=self.reply())
        path = self.home / CODEX_AGENTS
        installed = path.read_bytes()
        outside = self.home.parent / "dotfiles"
        outside.mkdir()
        (self.home / ".codex").rename(outside / "codex")
        (self.home / ".codex").symlink_to(outside / "codex")
        report = uninstall(self.state, self.home)
        item = next(f for f in report.files if f.file == str(path))
        self.assertEqual(item.status, "mismatch")
        self.assertEqual((outside / "codex" / "AGENTS.md").read_bytes(), installed)
        self.assertTrue((self.home / ".codex").is_symlink())


class LinkPresentAtApplyRepointed(InstallCase):
    def test_uninstall_leaves_a_repointed_link_present_at_apply_and_its_new_target(self):
        old = self.home.parent / "old-soul.md"
        old.write_text("old soul\n", encoding="utf-8")
        path = self.home / HERMES_SOUL
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(old)
        apply(self.home, self.state, reply_form=self.reply())
        installed = old.read_bytes()
        new = self.home.parent / "new-soul.md"
        new.write_bytes(installed)
        path.unlink()
        path.symlink_to(new)
        report = uninstall(self.state, self.home)
        item = next(f for f in report.files if f.file == str(path))
        self.assertEqual(item.status, "mismatch")
        self.assertEqual(new.read_bytes(), installed)
        self.assertTrue(path.is_symlink())


class RollbackLinkRepointed(unittest.TestCase):
    def test_rollback_leaves_a_link_repointed_during_the_run_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "file.md"
            path.write_text("before\n", encoding="utf-8")
            outside = root / "moved.md"
            run = install_run.Run(root / "state")
            run.record(path, kind="block", agent="codex", added=[], data=b"before\n")
            path.write_text("after\n", encoding="utf-8")
            path.rename(outside)
            path.symlink_to(outside)
            with self.assertRaises(InstallFault):
                run.rollback()
            self.assertEqual(outside.read_text(encoding="utf-8"), "after\n")
            self.assertTrue(path.is_symlink())


class EntryProgram(unittest.TestCase):
    def test_options_and_keywords_whose_next_word_is_an_operand_name_no_program(self):
        for command in (
            "env -S 'run-hook --token' s3cr3tvalue",
            "env FOO=1 -S hunter2",
            "env --split-string='run-hook' hunter2",
            "set -- hunter2",
            "trap 'hunter2' EXIT",
            "export hunter2",
            "exit hunter2",
            "true hunter2",
            "false hunter2",
        ):
            with self.subTest(command=command):
                self.assertEqual(entry_name.program(command), "a command")


class HermesFlowEntry(InstallCase):
    def test_the_check_names_a_flow_style_entry_of_another_tool(self):
        self.write(
            ".hermes/config.yaml",
            "hooks:\n  other_event:\n    - {command: 'other-tool pre', timeout: 3}\n",
        )
        report = check(self.home, self.state)
        hermes = next(a for a in report.agents if a.name == "hermes")
        self.assertEqual(hermes.other_entries["other_event"], "other-tool")


if __name__ == "__main__":
    unittest.main()
