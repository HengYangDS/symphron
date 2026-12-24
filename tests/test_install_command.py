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
        code, out, err = self.call(*argv)
        self.assertEqual(code, 2)
        self.assertEqual(err, "")
        self.assertTrue(out.startswith("symphron install: refused\n"), out)
        self.assertIn("usage: symphron install", out)
        self.assertEqual(self.digest(CLAUDE), before)
        self.assertEqual(self.runs(), [])

    def test_the_command_reads_a_plan_from_its_arguments(self):
        code, out, _ = self.call("install", "--json")
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual(list(report)[:4], ["schema_version", "ok", "state", "command"])
        self.assertEqual(
            (report["ok"], report["state"], report["command"]),
            (True, "waiting", "symphron install"),
        )
        self.assertEqual(
            [agent["name"] for agent in report["agents"]], ["claude-code", "codex", "hermes"]
        )

    def test_the_check_document_keeps_the_command_header_and_names_the_program(self):
        apply(self.home, self.state)
        with mock.patch(
            "symphron.install.check.shutil.which", return_value="/invented/bin/symphron"
        ):
            code, out, err = self.call("install", "--check", "--json")
        self.assertEqual((code, err), (0, ""))
        document = json.loads(out)
        self.assertEqual(list(document)[:4], ["schema_version", "ok", "state", "command"])
        self.assertEqual(document["command"], "symphron install")
        self.assertIn(document["state"], ("ok", "waiting"))
        self.assertEqual(document["symphron"], "/invented/bin/symphron")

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
        text = self.run_command("install", "--check")
        faults = [line for line in text.splitlines() if line.startswith("record —")]
        self.assertEqual(len(faults), 1)
        self.assertIn(f"{self.state / 'config.toml'} is not valid TOML (", faults[0])

    def run_command(self, *argv):
        code, out, err = self.call(*argv)
        self.assertEqual(code, 0, err)
        return out

    def test_the_check_prints_an_unreleased_run_by_name(self):
        (self.state / "install" / "20260101T000000Z-1").mkdir(parents=True)
        text = self.run_command("install", "--check")
        self.assertEqual(
            [line for line in text.splitlines() if line.startswith("unreleased run")],
            ["unreleased run 20260101T000000Z-1       no manifest"],
        )

    def test_the_check_prints_an_unreleased_run_with_a_manifest(self):
        apply(self.home, self.state)
        run = self.runs()[0]
        text = self.run_command("install", "--check")
        self.assertEqual(
            [line for line in text.splitlines() if line.startswith("unreleased run")],
            [f"unreleased run {run}  manifest present"],
        )

    def test_the_apply_text_lists_each_agent_and_records_the_run(self):
        text = self.run_command("install", "--apply")
        run = self.runs()[0]
        self.assertEqual(
            text.splitlines(),
            [
                "symphron install: ok",
                f"claude-code  {self.home / CLAUDE} — written",
                f"codex        {self.home / CODEX_HOOKS} — written",
                f"hermes       {self.home / '.hermes/config.yaml'} — absent",
                f"skill        {self.home / '.claude/skills/symphron-record/SKILL.md'} — written",
                f"skill        {self.home / '.claude/skills/symphron-closeout/SKILL.md'} — written",
                f"skill        {self.home / '.codex/skills/symphron-record/SKILL.md'} — written",
                f"skill        {self.home / '.codex/skills/symphron-closeout/SKILL.md'} — written",
                f"run          {run} recorded",
                "next         symphron install --uninstall",
            ],
        )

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
        code, out, err = self.call("install", "--reply-form", str(missing))
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertTrue(out.startswith("symphron install: refused\n"), out)
        self.assertIn(f"{missing} cannot be read as UTF-8 text", out)

    def uninstall_line(self, text, label):
        """The frame line for one label."""
        return next(line for line in text.splitlines() if line.startswith(label))

    def test_the_uninstall_text_names_each_restored_file_and_no_run_left(self):
        before = {relative: self.digest(relative) for relative in (CLAUDE, CODEX_HOOKS)}
        apply(self.home, self.state, reply_form=self.reply())
        text = self.run_command("install", "--uninstall")
        self.assertEqual(text.splitlines()[0], "symphron install: ok")
        for relative, digest in before.items():
            with self.subTest(file=relative):
                line = self.uninstall_line(text, str(self.home / relative))
                self.assertEqual(
                    line.split(),
                    [str(self.home / relative), "restored"]
                    + f"(before {digest}; now {digest})".split(),
                )
        # a file the install created is removed, and its line carries no hashes
        self.assertIn(f"{self.home / CODEX_AGENTS}", text)
        self.assertFalse((self.home / CODEX_AGENTS).exists())
        self.assertEqual(text.splitlines()[-1].split(), ["runs", "none"])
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
        self.assertEqual(
            line.split(),
            [str(self.home / CLAUDE), "mismatch"]
            + f"(before {before_hash}; now {after_hash})".split(),
        )

    def test_the_uninstall_text_marks_an_absent_before_hash_as_absent(self):
        apply(self.home, self.state, reply_form=self.reply())
        path = self.home / CODEX_AGENTS
        path.write_text("My notes.\n" + path.read_text(encoding="utf-8"), encoding="utf-8")
        text = self.run_command("install", "--uninstall")
        line = next(
            line for line in text.splitlines() if "AGENTS.md" in line and "mismatch" in line
        )
        self.assertEqual(
            line.split(),
            [str(path), "mismatch"] + f"(before absent; now {self.digest(CODEX_AGENTS)})".split(),
        )

    def test_the_check_text_names_the_hashes_of_a_reply_form_that_differs(self):
        apply(self.home, self.state, reply_form=self.reply())
        changed = self.reply("Speak differently.\n")
        text = self.run_command("install", "--check", "--reply-form", str(changed))
        lines = [
            line for line in text.splitlines() if "reply form" in line and " different (" in line
        ]
        self.assertEqual(len(lines), 2)
        for line in lines:
            self.assertIn("source sha256:", line)
            self.assertIn("block sha256:", line)

    def test_the_check_text_names_the_source_hash_of_an_absent_block(self):
        self.write(CODEX_AGENTS, "Existing.\n")
        self.write(HERMES_SOUL, "Existing.\n")
        text = self.run_command("install", "--check", "--reply-form", str(self.reply()))
        line = next(
            line
            for line in text.splitlines()
            if line.startswith("codex reply form") and " absent (" in line
        )
        self.assertIn("source sha256:", line)


if __name__ == "__main__":
    unittest.main()
