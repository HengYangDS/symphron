"""CLI flags the commands do not take are refused with the usage and exit status 2, and leave
their configuration as it was; on invented records only."""

import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from symphron.cli import main

BODY = """### D-1 · decision · active

- Words: 「Keep the public API unchanged.」
"""


class RefusedFlags(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.home = root / "symphron"
        self.home.mkdir()
        self.body = root / "record.md"
        self.body.write_text(BODY, encoding="utf-8")
        self.inside = root / "work"
        self.inside.mkdir()
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{self.inside}"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )

    def tearDown(self):
        self.folder.cleanup()

    def run_cli(self, *arguments):
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}),
            redirect_stdout(out),
            redirect_stderr(out),
        ):
            code = main(list(arguments))
        return code, out.getvalue()

    def test_record_extend_refuses_a_body_it_does_not_take(self):
        before = (self.home / "config.toml").read_bytes()
        code, out = self.run_cli(
            "record",
            "extend",
            "--name",
            "invented",
            "--until",
            "2099-12-31",
            "--body",
            str(self.home.parent / "other.md"),
        )
        self.assertEqual(code, 2)
        self.assertIn("usage:", out)
        self.assertEqual((self.home / "config.toml").read_bytes(), before)

    def test_record_refuses_a_missing_or_unknown_subcommand_and_stray_arguments(self):
        before = (self.home / "config.toml").read_bytes()
        scope = str(self.inside)
        for argv in (
            ["record"],
            ["record", "remove"],
            ["record", "status", "--json"],
            ["record", "init", "--body"],
            ["record", "init", "--body", "--scope", scope],
            ["record", "init", "--colour", "red"],
            ["record", "extend", "--name", "invented", "--scope", scope],
            ["record", "extend", "--name", "invented", "--session", "s-1"],
            ["record", "extend", "--name", "invented", "--budget", "80"],
        ):
            with self.subTest(argv=argv):
                code, out = self.run_cli(*argv)
                self.assertEqual(code, 2)
                self.assertIn("usage: symphron record init", out)
        self.assertEqual((self.home / "config.toml").read_bytes(), before)

    def test_record_status_and_extend_print_a_fault_and_return_one(self):
        for argv, fault in (
            (["record", "extend", "--until", "2099-12-31"], "needs `--name`"),
            (["record", "extend", "--name", "invented"], "needs `--until`"),
            (
                ["record", "extend", "--name", "other", "--until", "2099-12-31"],
                "no record is named",
            ),
        ):
            with self.subTest(argv=argv):
                code, out = self.run_cli(*argv)
                self.assertEqual(code, 1)
                self.assertIn("symphron record: ", out)
                self.assertIn(fault, out)
        (self.home / "config.toml").write_text("not: [valid toml\n", encoding="utf-8")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 1)
        self.assertIn("symphron record: ", out)
        self.assertIn("is not valid TOML", out)

    def test_top_level_usage_lists_every_command_and_its_flags(self):
        (self.home / "config.toml").unlink()
        code, out = self.run_cli()
        self.assertEqual(code, 2)
        self.assertEqual(
            out.splitlines(),
            [
                "usage: symphron hook claude-code|codex|hermes  (reads the hook payload on standard"
                " input)",
                "       symphron install [--apply|--uninstall|--check] [--reply-form PATH]"
                " [--output-style PATH] [--json]",
                "       symphron convention  (prints the convention for agents)",
                "       symphron record init --body PATH (--scope DIR | --session ID |"
                " --conversation ID)... [--new] --until YYYY-MM-DD",
                "       symphron record extend --name NAME --until YYYY-MM-DD",
                "       symphron record import --record NAME",
                "       symphron record render --record NAME",
                "       symphron record status",
                "       symphron destination set --record NAME --message ID (--item ITEM |"
                " --none REASON) --agent AGENT --session ID",
                "       symphron destination list [--record NAME] [--limit N]",
                "       symphron item add --record NAME --id ID --level LEVEL [--state STATE]"
                " [--reading TEXT] [--field LABEL=VALUE]... [--applies PATTERN]..."
                " [--everywhere] [--agent AGENT --session ID]",
                "       symphron item change --record NAME --id ID [--level LEVEL]"
                " [--field LABEL=VALUE]... [--applies PATTERN]... [--everywhere]"
                " [--agent AGENT --session ID]",
                "       symphron item read --record NAME --id ID --text TEXT"
                " [--agent AGENT --session ID]",
                "       symphron item state --record NAME --id ID --state STATE"
                " [--agent AGENT --session ID]",
                "       symphron item withdraw --record NAME --id ID [--agent AGENT --session ID]",
                "       symphron item split --record NAME --id ID --into ID [--into ID]..."
                " [--agent AGENT --session ID]",
                "       symphron item list --record NAME",
                "       symphron --version",
            ],
        )

    def test_destination_refuses_a_missing_or_unknown_flag_or_combination(self):
        before = (self.home / "config.toml").read_bytes()
        for argv in (
            ["destination"],
            ["destination", "move"],
            [
                "destination",
                "set",
                "--record",
                "invented",
                "--message",
                "m-1",
                "--agent",
                "a",
                "--session",
                "s",
            ],
            [
                "destination",
                "set",
                "--record",
                "invented",
                "--message",
                "m-1",
                "--item",
                "D-1",
                "--none",
                "question",
                "--agent",
                "a",
                "--session",
                "s",
            ],
            ["destination", "set", "--record", "invented", "--message", "m-1", "--item", "D-1"],
            [
                "destination",
                "set",
                "--record",
                "invented",
                "--message",
                "m-1",
                "--item",
                "D-1",
                "--agent",
                "a",
                "--session",
                "s",
                "--scope",
                "x",
            ],
            ["destination", "list", "--limit", "-1"],
            ["destination", "list", "--limit", "x"],
            ["destination", "list", "--item", "D-1"],
            ["destination", "list", "--record"],
        ):
            with self.subTest(argv=argv):
                code, out = self.run_cli(*argv)
                self.assertEqual(code, 2)
                self.assertIn("usage: symphron destination set", out)
        self.assertEqual((self.home / "config.toml").read_bytes(), before)

    def test_install_refuses_flags_its_operation_does_not_take(self):
        for arguments in (
            ("install", "--output-style", "style.md"),
            ("install", "--apply", "--output-style", "style.md"),
            ("install", "--uninstall", "--reply-form", "form.md"),
        ):
            with self.subTest(arguments=arguments):
                code, out = self.run_cli(*arguments)
                self.assertEqual(code, 2)
                self.assertIn("usage:", out)


if __name__ == "__main__":
    unittest.main()
