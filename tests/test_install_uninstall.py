"""The install command's uninstall over invented configuration files."""

import unittest

from install_case import CLAUDE, CODEX_AGENTS, CODEX_HOOKS, HERMES_SOUL, InstallCase

from symphron.install import apply, uninstall


class Uninstall(InstallCase):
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


if __name__ == "__main__":
    unittest.main()
