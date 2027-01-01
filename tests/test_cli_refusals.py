"""CLI flags the commands do not take are refused with the usage and exit status 2, and leave
their configuration as it was; on invented records only."""

import io
import json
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


class CliCase:
    """An invented configuration and a runner that folds standard error into the output."""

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


class RefusedFlags(CliCase, unittest.TestCase):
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

    def test_record_import_and_render_refuse_json_as_the_value_of_record(self):
        before = self.body.read_bytes()
        for sub in ("import", "render"):
            with self.subTest(sub=sub):
                code, out = self.run_cli("record", sub, "--record", "--json", "invented")
                self.assertEqual(code, 2, out)
                self.assertIn("usage:", out)
        self.assertEqual(self.body.read_bytes(), before)

    def test_record_refuses_a_missing_or_unknown_subcommand_and_stray_arguments(self):
        before = (self.home / "config.toml").read_bytes()
        scope = str(self.inside)
        for argv in (
            ["record"],
            ["record", "remove"],
            ["record", "status", "extra"],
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
                self.assertTrue(out.startswith("symphron record extend: refused\n"), out)
                self.assertIn(fault, out)
        (self.home / "config.toml").write_text("not: [valid toml\n", encoding="utf-8")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("symphron record status: refused\n"), out)
        self.assertIn("is not valid TOML", out)

    def test_an_expired_record_names_the_command_that_extends_it(self):
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{self.inside}"]\nuntil = "2020-01-01"\n',
            encoding="utf-8",
        )
        for argv in (
            ("record", "render", "--record", "invented"),
            ("record", "import", "--record", "invented"),
        ):
            code, out = self.run_cli(*argv)
            self.assertEqual(code, 1, out)
            self.assertIn("symphron record extend --name invented --until <YYYY-MM-DD>", out)

    def test_top_level_usage_lists_every_command_and_its_flags(self):
        (self.home / "config.toml").unlink()
        code, out = self.run_cli()
        self.assertEqual(code, 2)
        usage = [
            "usage: symphron hook claude-code|codex|hermes  (reads the hook payload on standard"
            " input)",
            "       symphron install [--apply|--uninstall|--check] [--reply-form PATH]"
            " [--output-style PATH] [--json]",
            "       symphron convention [--json]  (prints the convention for agents)",
            "       symphron record init --body PATH (--scope DIR | --session ID |"
            " --conversation ID)... [--name NAME] [--budget CHARS] [--new]"
            " --until YYYY-MM-DD [--json]",
            "       symphron record extend --name NAME --until YYYY-MM-DD [--json]",
            "       symphron record import --record NAME [--json]",
            "       symphron record render --record NAME [--json]",
            "       symphron record status [--json]",
            "       symphron destination set --record NAME --message ID (--item ITEM |"
            " --none REASON) --agent AGENT --session ID [--json]",
            "       symphron destination list [--record NAME] [--limit N] [--json]",
            "       symphron item add --record NAME --id ID --level LEVEL [--state STATE]"
            " [--reading TEXT] [--field LABEL=VALUE]... [--applies PATTERN]..."
            " [--everywhere] [--agent AGENT --session ID] [--json]",
            "       symphron item change --record NAME --id ID [--level LEVEL]"
            " [--field LABEL=VALUE]... [--applies PATTERN]... [--everywhere]"
            " [--agent AGENT --session ID] [--json]",
            "       symphron item read --record NAME --id ID --text TEXT"
            " [--agent AGENT --session ID] [--json]",
            "       symphron item state --record NAME --id ID --state STATE"
            " [--agent AGENT --session ID] [--json]",
            "       symphron item withdraw --record NAME --id ID [--agent AGENT"
            " --session ID] [--json]",
            "       symphron item split --record NAME --id ID --into ID [--into ID]..."
            " [--agent AGENT --session ID] [--json]",
            "       symphron item list --record NAME [--json]",
            "       symphron item show --record NAME --id ID [--json]",
            "       symphron entry withdraw --record NAME --ledger words|questions --message ID"
            " [--agent AGENT --session ID] [--json]",
            "       symphron --version [--json]",
        ]
        self.assertEqual(
            out.splitlines(),
            [
                "symphron: refused",
                "no command is named",
                "evidence  (no arguments)",
                "impact    nothing changed",
                "fix       " + usage[0],
                *["          " + line for line in usage[1:]],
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


class JsonRefusals(CliCase, unittest.TestCase):
    """Every command's refusal as a JSON document on standard output, standard error empty."""

    def run_json(self, *arguments):
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            code = main(list(arguments))
        return code, out.getvalue(), err.getvalue()

    def assert_refusal(self, arguments, code, command):
        exit_code, out, err = self.run_json(*arguments)
        self.assertEqual(exit_code, code, out)
        self.assertEqual(err, "")
        document = json.loads(out)
        self.assertEqual(list(document), ["schema_version", "ok", "state", "command", "problem"])
        self.assertEqual(
            (document["schema_version"], document["ok"], document["state"], document["command"]),
            (1, False, "refused", command),
        )
        self.assertEqual(list(document["problem"]), ["title", "evidence", "impact", "fix"])
        self.assertTrue(document["problem"]["title"])
        self.assertTrue(document["problem"]["fix"])
        return document["problem"]

    def test_each_command_refuses_usage_in_json_and_exits_two(self):
        for arguments, command, title in (
            (["--json"], "symphron", "no command is named"),
            (["install", "--bogus", "--json"], "symphron install", "invalid arguments"),
            (["record", "--json"], "symphron record", "invalid arguments"),
            (["destination", "--json"], "symphron destination", "invalid arguments"),
            (["item", "--json"], "symphron item", "invalid arguments"),
        ):
            with self.subTest(arguments=arguments):
                problem = self.assert_refusal(arguments, 2, command)
                self.assertEqual(problem["title"], title)
                self.assertIn("usage:", problem["fix"])

    def test_each_command_refuses_a_fault_in_json_and_exits_one(self):
        missing = self.home.parent / "missing.md"
        problem = self.assert_refusal(
            ["install", "--reply-form", str(missing), "--json"], 1, "symphron install"
        )
        self.assertIn("cannot be read", problem["title"])
        (self.home / "config.toml").write_text("not: [valid toml\n", encoding="utf-8")
        for arguments, command in (
            (["record", "status", "--json"], "symphron record status"),
            (["destination", "list", "--json"], "symphron destination list"),
            (
                [
                    "item",
                    "add",
                    "--record",
                    "invented",
                    "--id",
                    "D-2",
                    "--level",
                    "decision",
                    "--json",
                ],
                "symphron item add",
            ),
        ):
            with self.subTest(arguments=arguments):
                problem = self.assert_refusal(arguments, 1, command)
                self.assertIn("TOML", problem["title"])

    def test_a_refusal_document_keeps_the_command_name_of_the_subcommand(self):
        code, out, err = self.run_json(
            "record", "extend", "--name", "absent", "--until", "2099-12-31", "--json"
        )
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        document = json.loads(out)
        self.assertEqual(document["command"], "symphron record extend")
        self.assertEqual(document["problem"]["impact"], "the record was not changed")

    def test_listing_commands_emit_their_document_in_json(self):
        ledgers = self.home / "records" / "invented"
        ledgers.mkdir(parents=True)
        (ledgers / "items.jsonl").write_text("", encoding="utf-8")
        for arguments, command, key in (
            (["record", "status", "--json"], "symphron record status", "records"),
            (["destination", "list", "--json"], "symphron destination list", "messages"),
            (["item", "list", "--record", "invented", "--json"], "symphron item list", "items"),
        ):
            with self.subTest(arguments=arguments):
                code, out, err = self.run_json(*arguments)
                self.assertEqual(code, 0, out)
                self.assertEqual(err, "")
                document = json.loads(out)
                self.assertEqual(list(document), ["schema_version", "ok", "state", "command", key])
                self.assertEqual(
                    (document["ok"], document["state"], document["command"]), (True, "ok", command)
                )
                self.assertIsInstance(document[key], list)
        code, out, err = self.run_json("record", "status", "--json")
        self.assertEqual([record["name"] for record in json.loads(out)["records"]], ["invented"])
        code, out, err = self.run_json("destination", "list", "--json")
        self.assertEqual(json.loads(out)["messages"], [])
        code, out, err = self.run_json("item", "list", "--record", "invented", "--json")
        self.assertEqual(json.loads(out)["items"], [])

    def test_the_convention_document_carries_the_convention_text(self):
        code, out, err = self.run_json("convention", "--json")
        self.assertEqual((code, err), (0, ""))
        document = json.loads(out)
        self.assertEqual(list(document), ["schema_version", "ok", "state", "command", "text"])
        self.assertEqual((document["state"], document["command"]), ("ok", "symphron convention"))
        self.assertTrue(document["text"])


if __name__ == "__main__":
    unittest.main()
