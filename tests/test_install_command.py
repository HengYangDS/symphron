"""The install command line over invented configuration files."""

import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest import mock

from install_case import InstallCase

from symphron.cli import main
from symphron.install import apply


class Command(InstallCase):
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
