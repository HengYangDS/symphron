"""The install command line over invented configuration files."""

import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from install_case import CLAUDE, CODEX_AGENTS, CODEX_HOOKS, HERMES_SOUL, InstallCase

from symphron.cli import main
from symphron.install import apply


class Command(InstallCase):
    # The command.

    def call(self, *argv):
        """Run the command against the invented home and records folder only; the exit status,
        standard output and standard error."""
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.state)}),
            mock.patch("symphron.cli.Path.home", return_value=self.home),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def assert_refused(self, *argv):
        before = self.digest(CLAUDE)
        code, _, err = self.call(*argv)
        self.assertEqual(code, 2)
        self.assertIn("usage: symphron install", err)
        self.assertEqual(self.digest(CLAUDE), before)
        self.assertEqual(self.runs(), [])

    def test_the_command_reads_a_plan_from_its_arguments(self):
        code, out, _ = self.call("install", "--json")
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual(
            [agent["name"] for agent in report["agents"]], ["claude-code", "codex", "hermes"]
        )

    def test_the_command_refuses_two_operations(self):
        self.assert_refused("install", "--apply", "--uninstall")

    def test_the_command_refuses_a_reply_form_that_is_another_flag(self):
        self.assert_refused("install", "--reply-form", "--apply")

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

    def run_command(self, *argv):
        code, out, err = self.call(*argv)
        self.assertEqual(code, 0, err)
        return out

    def test_the_check_prints_an_unreleased_run_by_name(self):
        (self.state / "install" / "20260101T000000Z-1").mkdir(parents=True)
        text = self.run_command("install", "--check")
        self.assertIn("unreleased run 20260101T000000Z-1 (no manifest)\n", text)
        self.assertNotIn("{'name'", text)

    def test_the_check_prints_an_unreleased_run_with_a_manifest(self):
        apply(self.home, self.state)
        run = self.runs()[0]
        text = self.run_command("install", "--check")
        self.assertIn(f"unreleased run {run}\n", text)
        self.assertNotIn("(no manifest)", text)

    def test_the_apply_text_lists_each_agent_and_records_the_run(self):
        text = self.run_command("install", "--apply")
        run = self.runs()[0]
        self.assertIn(f"claude-code: {self.home / CLAUDE} — written\n", text)
        self.assertIn(f"codex: {self.home / CODEX_HOOKS} — written\n", text)
        self.assertIn(f"hermes: {self.home / '.hermes/config.yaml'} — absent\n", text)
        self.assertIn(f"run {run} recorded; `symphron install --uninstall` removes it", text)
        self.assertNotIn("reply form", text)

    def test_the_command_refuses_options_outside_their_operation(self):
        for argv in (
            ["install", "--uninstall", "--reply-form", "x"],
            ["install", "--apply", "--output-style", "x"],
            ["install", "--bogus"],
        ):
            with self.subTest(argv=argv):
                self.assert_refused(*argv)

    def test_the_command_prints_an_install_fault_and_returns_one(self):
        missing = Path(self.folder.name) / "missing.md"
        code, _, err = self.call("install", "--reply-form", str(missing))
        self.assertEqual(code, 1)
        self.assertIn("symphron install:", err)

    def test_the_uninstall_text_names_each_restored_file_and_no_run_left(self):
        before = {relative: self.digest(relative) for relative in (CLAUDE, CODEX_HOOKS)}
        apply(self.home, self.state, reply_form=self.reply())
        text = self.run_command("install", "--uninstall")
        for relative, digest in before.items():
            with self.subTest(file=relative):
                self.assertIn(
                    f"{self.home / relative}: restored (before {digest}; now {digest})\n", text
                )
        # a file the install created is removed, and its line carries no hashes
        self.assertIn(f"{self.home / CODEX_AGENTS}: restored\n", text)
        self.assertFalse((self.home / CODEX_AGENTS).exists())
        self.assertTrue(text.endswith("runs: \n"), text)
        self.assertEqual(self.runs(), [])

    def test_the_uninstall_text_names_the_before_and_now_hashes_of_a_changed_file(self):
        before_hash = self.digest(CLAUDE)
        apply(self.home, self.state)
        changed = self.read(CLAUDE)
        changed["outputStyle"] = "someone-else"
        self.write(CLAUDE, changed)
        text = self.run_command("install", "--uninstall")
        after_hash = self.digest(CLAUDE)
        line = next(
            line
            for line in text.splitlines()
            if ".claude/settings.json" in line and "mismatch" in line
        )
        self.assertIn(before_hash, line)
        self.assertIn(after_hash, line)
        self.assertNotEqual(before_hash, after_hash)

    def test_the_uninstall_text_marks_an_absent_before_hash_as_absent(self):
        apply(self.home, self.state, reply_form=self.reply())
        path = self.home / CODEX_AGENTS
        path.write_text("My notes.\n" + path.read_text(encoding="utf-8"), encoding="utf-8")
        text = self.run_command("install", "--uninstall")
        line = next(
            line for line in text.splitlines() if "AGENTS.md" in line and "mismatch" in line
        )
        self.assertIn("before absent;", line)
        self.assertNotIn("None", line)

    def test_the_check_text_names_the_hashes_of_a_reply_form_that_differs(self):
        apply(self.home, self.state, reply_form=self.reply())
        changed = self.reply("Speak differently.\n")
        text = self.run_command("install", "--check", "--reply-form", str(changed))
        lines = [line for line in text.splitlines() if "reply form: different" in line]
        self.assertEqual(len(lines), 2)
        for line in lines:
            self.assertIn("source sha256:", line)
            self.assertIn("block sha256:", line)

    def test_the_check_text_names_the_source_hash_of_an_absent_block(self):
        self.write(CODEX_AGENTS, "Existing.\n")
        self.write(HERMES_SOUL, "Existing.\n")
        text = self.run_command("install", "--check", "--reply-form", str(self.reply()))
        line = next(line for line in text.splitlines() if "codex reply form: absent" in line)
        self.assertIn("source sha256:", line)


if __name__ == "__main__":
    unittest.main()
