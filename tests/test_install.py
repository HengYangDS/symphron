"""The install command: plan, apply, uninstall and check over invented configuration files."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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

    def test_the_apply_adds_entries_beside_other_tools(self):
        apply(self.home, self.state)
        self.assertIn("symphron hook claude-code", self.commands(CLAUDE, "UserPromptSubmit"))
        self.assertIn("other-tool prompt", self.commands(CLAUDE, "UserPromptSubmit"))
        self.assertEqual(self.read(CLAUDE)["outputStyle"], "kept")
        self.assertIn("symphron hook codex", self.commands(CODEX_HOOKS, "UserPromptSubmit"))

    def test_the_apply_writes_each_event_once(self):
        apply(self.home, self.state)
        apply(self.home, self.state)
        for event in ("UserPromptSubmit", "SessionStart", "Stop"):
            self.assertEqual(
                self.commands(CLAUDE, event).count("symphron hook claude-code"), 1, event
            )

    def test_a_configuration_that_cannot_be_read_is_named_and_the_rest_still_written(self):
        self.write(CODEX_HOOKS, "{not json\n")
        report = apply(self.home, self.state)
        codex = next(a for a in report["agents"] if a["name"] == "codex")
        self.assertIn("refused", codex["status"])
        self.assertIn("symphron hook claude-code", self.commands(CLAUDE, "UserPromptSubmit"))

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
        runs = self.state / "install"
        self.assertFalse(runs.exists() and any(runs.iterdir()))

    def test_the_uninstall_restores_the_recorded_hashes(self):
        before = self.digest(CLAUDE), self.digest(CODEX_HOOKS)
        apply(self.home, self.state)
        report = uninstall(self.state)
        self.assertEqual((self.digest(CLAUDE), self.digest(CODEX_HOOKS)), before)
        self.assertTrue(all(item["status"] == "restored" for item in report["files"]))

    def test_the_uninstall_reports_a_file_changed_after_installation(self):
        apply(self.home, self.state)
        changed = self.read(CLAUDE)
        changed["outputStyle"] = "someone-else"
        self.write(CLAUDE, changed)
        report = uninstall(self.state)
        claude = next(item for item in report["files"] if item["file"].endswith("settings.json"))
        self.assertEqual(claude["status"], "mismatch")
        self.assertEqual(self.read(CLAUDE)["outputStyle"], "someone-else")

    def test_the_reply_form_is_one_block_in_the_carriers_that_hold_text(self):
        reply = Path(self.folder.name) / "reply.md"
        reply.write_text(REPLY, encoding="utf-8")
        apply(self.home, self.state, reply_form=reply)
        for relative in (CODEX_AGENTS, HERMES_SOUL):
            text = (self.home / relative).read_text(encoding="utf-8")
            self.assertIn(REPLY.strip(), text)
            self.assertEqual(text.count("symphron:reply-form:begin"), 1)

    def test_the_reply_form_block_is_replaced_in_place(self):
        reply = Path(self.folder.name) / "reply.md"
        reply.write_text(REPLY, encoding="utf-8")
        apply(self.home, self.state, reply_form=reply)
        reply.write_text("A second reply form.\n", encoding="utf-8")
        apply(self.home, self.state, reply_form=reply)
        text = (self.home / CODEX_AGENTS).read_text(encoding="utf-8")
        self.assertIn("A second reply form.", text)
        self.assertNotIn(REPLY.strip(), text)
        self.assertEqual(text.count("symphron:reply-form:begin"), 1)

    def test_no_block_is_written_without_a_reply_form_file(self):
        apply(self.home, self.state)
        self.assertFalse((self.home / HERMES_SOUL).exists())
        self.assertFalse((self.home / CODEX_AGENTS).exists())

    def test_the_check_reports_a_completed_installation(self):
        apply(self.home, self.state)
        report = check(self.home, self.state)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertTrue(claude["present"])
        self.assertTrue(all(state == "present" for state in claude["entries"].values()))

    def test_the_check_names_a_missing_command(self):
        apply(self.home, self.state)
        with mock.patch("symphron.install.shutil.which", return_value=None):
            report = check(self.home, self.state)
        self.assertIsNone(report["command"])
        self.assertIn("PATH", report["fix"])

    def test_the_check_lists_an_unreleased_run(self):
        apply(self.home, self.state)
        report = check(self.home, self.state)
        self.assertEqual(len(report["runs"]), 1)


if __name__ == "__main__":
    unittest.main()
