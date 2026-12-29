"""Install cases from the seventh audit, 2026-12-29; on invented homes only."""

import unittest
from unittest import mock

from install_case import CLAUDE, InstallCase

from symphron.install import InstallFault, apply, hermes_hooks, install_run, uninstall
from symphron.install import inspect as inspect_module

OURS = "symphron hook claude-code"
TIMEOUT = 15


class HermesQuotes(InstallCase):
    def test_an_unterminated_quoted_command_is_refused(self):
        text = "hooks:\n  pre_llm_call:\n    - command: 'symphron hook hermes\n      timeout: 15\n"
        path = self.write(".hermes/config.yaml", text)
        with self.assertRaises(InstallFault):
            hermes_hooks.states(text, path, ("pre_llm_call",), "symphron hook hermes", TIMEOUT)

    def test_a_stray_dash_line_under_an_item_is_refused(self):
        text = (
            "hooks:\n  pre_llm_call:\n    - command: 'symphron hook hermes'\n"
            "      timeout: 15\n      - stray\n"
        )
        path = self.write(".hermes/config.yaml", text)
        with self.assertRaises(InstallFault):
            hermes_hooks.states(text, path, ("pre_llm_call",), "symphron hook hermes", TIMEOUT)


class RunFailures(InstallCase):
    def test_a_failed_wrote_rolls_the_run_back(self):
        original = install_run.Run.wrote

        def fail_skills(run, path, written):
            if "skills" in str(path):
                raise OSError("disk full")
            return original(run, path, written)

        before = (self.home / CLAUDE).read_bytes()
        with mock.patch.object(install_run.Run, "wrote", fail_skills):
            with self.assertRaises(InstallFault):
                apply(self.home, self.state)
        self.assertEqual((self.home / CLAUDE).read_bytes(), before)
        self.assertEqual(self.runs(), [])
        self.assertFalse(
            inspect_module.skill_path(self.home, "claude-code", "symphron-record").exists()
        )

    def test_a_run_with_no_items_leaves_no_directory(self):
        run = install_run.Run(self.state)
        path = self.home / "gone.txt"
        run.record(path, kind="skill", agent="claude-code", added=["gone"])
        run.forget(path)
        run.finish()
        self.assertFalse(run.root.exists())


class UnreadableConfig(InstallCase):
    def test_an_unreadable_agent_folder_reports_unreadable_entries(self):
        folder = self.home / ".codex"
        folder.chmod(0o000)
        try:
            found = inspect_module.Inspect(self.home).agent("codex")
        finally:
            folder.chmod(0o755)
        self.assertEqual(set(found.entries.values()), {"unreadable"})


class ReplyFormCarrier(InstallCase):
    def test_a_crlf_carrier_keeps_its_line_endings(self):
        self.write(".codex/AGENTS.md", "hello\r\nworld\r\n")
        apply(self.home, self.state, reply_form=self.reply())
        data = (self.home / ".codex/AGENTS.md").read_bytes()
        self.assertIn(b"world\r\n\r\n<!--", data)
        self.assertNotIn(b"\r\n\n", data)
        self.assertTrue(data.endswith(b"\r\n"))


class DriftedUninstall(InstallCase):
    def test_uninstall_removes_only_one_of_two_identical_entries(self):
        apply(self.home, self.state)
        document = self.read(CLAUDE)
        event = next(
            name
            for name, groups in document["hooks"].items()
            if any(
                entry.get("command") == OURS for group in groups for entry in group.get("hooks", [])
            )
        )
        document["hooks"][event].append({"hooks": [{"type": "command", "command": OURS}]})
        self.write(CLAUDE, document)
        uninstall(self.state, self.home)
        commands = self.commands(CLAUDE, event)
        self.assertEqual(commands.count(OURS), 1)


if __name__ == "__main__":
    unittest.main()
