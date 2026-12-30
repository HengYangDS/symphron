"""Command line, screen and reading edge cases the fourth audit found."""

import datetime as dt
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from symphron import reading, screen
from symphron.cli import INSTALL_USAGE, main
from symphron.record import Ledgers, adopt, registry
from symphron.screen import display_width, parse_flags, wrap

BODY = """### G-1 · goal · active

- Words: 「keep my words」.
"""


class Binary(io.StringIO):
    """A stream whose buffer is bytes, as a real standard output's is."""

    def __init__(self):
        super().__init__()
        self.buffer = io.BytesIO()


class RunCase:
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.home = root / "symphron"
        self.home.mkdir()
        self.body = root / "record.md"
        self.body.write_text(BODY, encoding="utf-8")
        self.inside = root / "work"
        self.inside.mkdir()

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

    def init_args(self, **overrides):
        values = {
            "--body": str(self.body),
            "--scope": str(self.inside),
            "--until": "2099-12-31",
        }
        values.update(overrides)
        args = ["record", "init"]
        for flag, value in values.items():
            args += [flag, value]
        return args


class OutputEncoding(RunCase, unittest.TestCase):
    def test_a_lone_surrogate_is_replaced_not_refused(self):
        stream = Binary()
        with mock.patch.object(sys, "stdout", stream):
            code, out = self.run_cli("--version")
        self.assertIn(code, (0, 1))
        self.assertNotIn("\ud800", out)

    def test_emit_text_writes_a_lone_surrogate_as_a_replacement_character(self):
        stream = Binary()
        screen.emit_text("a\ud800b", out=stream)
        self.assertEqual(stream.buffer.getvalue(), "a\ufffdb".encode())

    def test_emit_hook_writes_a_lone_surrogate_as_a_replacement_character(self):
        stream = Binary()
        screen.emit_hook({"context": "a\udcffb"}, out=stream)
        self.assertEqual(json.loads(stream.buffer.getvalue().decode()), {"context": "a\ufffdb"})

    def test_an_argument_that_is_not_utf_8_is_refused_without_a_traceback(self):
        before = self.body.read_bytes()
        code, out = self.run_cli("record", "import", "--record", "\udcff")
        self.assertEqual(code, 1, out)
        self.assertNotIn("Traceback", out)
        code, out = self.run_cli("item", "read", "--record", "x", "--id", "G-1", "--text", "\udcff")
        self.assertEqual(code, 1, out)
        self.assertNotIn("Traceback", out)
        code, out = self.run_cli("\udcff")
        self.assertEqual(code, 2)
        self.assertTrue(out.startswith("symphron: refused"), out)
        self.assertEqual(self.body.read_bytes(), before)


class HookOutput(RunCase, unittest.TestCase):
    def hook(self, event, *, stdout=None, handle=None, modules=None):
        payload = io.StringIO(json.dumps({"hook_event_name": event}))
        patches = [
            mock.patch.object(sys, "stdin", payload),
            mock.patch.object(sys, "stdout", stdout),
        ]
        if handle is not None:
            patches.append(mock.patch("symphron.delivery.handle", side_effect=handle))
        if modules is not None:
            patches.append(mock.patch.dict(sys.modules, modules))
        with ExitStack() as stack:
            for patch in patches:
                stack.enter_context(patch)
            return main(["hook", "claude-code"])

    def test_a_closed_stdout_exits_zero(self):
        answer = {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit"}}
        self.assertEqual(self.hook("UserPromptSubmit", stdout=None, handle=lambda *a: answer), 0)

    def test_a_broken_delivery_package_exits_zero(self):
        self.assertEqual(
            self.hook("UserPromptSubmit", stdout=None, modules={"symphron.delivery": None}),
            0,
        )
        printed = io.StringIO()
        self.assertEqual(
            self.hook("UserPromptSubmit", stdout=printed, modules={"symphron.delivery": None}),
            0,
        )
        written = json.loads(printed.getvalue())
        self.assertIn("symphron hook failed", written["hookSpecificOutput"]["additionalContext"])


class HookStdinFailure(RunCase, unittest.TestCase):
    def test_a_prompt_event_keeps_the_failure_line_when_delivery_raises(self):
        out = io.StringIO()
        payload = io.StringIO(json.dumps({"hook_event_name": "UserPromptSubmit"}))
        with (
            mock.patch.object(sys, "stdin", payload),
            redirect_stdout(out),
            mock.patch("symphron.delivery.handle", side_effect=RuntimeError("boom")),
        ):
            self.assertEqual(main(["hook", "claude-code"]), 0)
        written = json.loads(out.getvalue())
        self.assertIn("boom", written["hookSpecificOutput"]["additionalContext"])


class EmptyValues(RunCase, unittest.TestCase):
    def test_empty_scope_name_and_body_are_refused_in_usage(self):
        before = (self.home / "config.toml").exists()
        for flag in ("--scope", "--name", "--body"):
            with self.subTest(flag=flag):
                code, out = self.run_cli(*self.init_args(**{flag: ""}))
                self.assertEqual(code, 2, out)
                self.assertIn("invalid arguments", out)
        self.assertEqual((self.home / "config.toml").exists(), before)

    def test_declare_refuses_an_empty_scope_and_an_empty_name(self):
        from symphron.record import RecordFault, declare

        for kwargs in (
            {"scope": [""], "name": None},
            {"scope": [str(self.inside)], "name": ""},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(RecordFault):
                    declare(
                        self.home,
                        body=str(self.body),
                        scope=kwargs["scope"],
                        name=kwargs["name"],
                        until="2099-12-31",
                    )


class RepeatedFlags(RunCase, unittest.TestCase):
    def test_a_repeated_single_valued_record_flag_is_refused(self):
        for flag, value in (
            ("--body", str(self.body)),
            ("--name", "invented"),
            ("--until", "2099-12-31"),
            ("--budget", "100"),
        ):
            with self.subTest(flag=flag):
                code, out = self.run_cli(*self.init_args(), flag, value, flag, value)
                self.assertEqual(code, 2, out)
                self.assertIn("invalid arguments", out)

    def test_a_repeated_single_valued_install_flag_is_refused(self):
        for argv in (
            ("install", "--reply-form", "a.md", "--reply-form", "b.md"),
            ("install", "--check", "--output-style", "a.md", "--output-style", "b.md"),
        ):
            with self.subTest(argv=argv):
                code, out = self.run_cli(*argv)
                self.assertEqual(code, 2, out)
                self.assertIn("invalid arguments", out)


class WrapWhitespace(unittest.TestCase):
    def test_a_leading_space_never_makes_an_empty_first_line(self):
        self.assertEqual(wrap(" hello", 5), ["hello"])
        self.assertEqual(wrap(" 漢", 1), ["漢"])
        self.assertEqual(wrap("  abc", 3), ["abc"])
        self.assertEqual(wrap("   ", 1), [""])


class InstallUsageLine(RunCase, unittest.TestCase):
    def test_the_install_usage_is_defined_once_and_printed_the_same_everywhere(self):
        code, out = self.run_cli("install", "--bogus")
        self.assertEqual(code, 2)
        self.assertIn("fix       usage: " + INSTALL_USAGE, out)
        code, out = self.run_cli()
        self.assertEqual(code, 2)
        self.assertIn("       " + INSTALL_USAGE + "\n", out)


class Stamps(unittest.TestCase):
    def test_one_stamp_form_is_shared(self):
        stamp = reading.now_stamp()
        self.assertRegex(stamp, r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        self.assertEqual(registry.STAMP, reading.STAMP)
        expected = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone()
        self.assertEqual(registry.local_time(stamp), expected.isoformat(sep=" "))


class FlagParser(unittest.TestCase):
    def test_fields_lists_and_switches_are_split_and_repeats_refused(self):
        parsed = parse_flags(
            ["--a", "1", "--b", "2", "--b", "3", "--c"],
            flags=("--a",),
            repeated=("--b",),
            switches=("--c",),
        )
        self.assertEqual(parsed, ({"--a": "1"}, {"--b": ["2", "3"]}, {"--c"}))
        for argv in (
            ["--a", "1", "--a", "2"],
            ["--c", "--c"],
            ["--a"],
            ["--z", "1"],
            ["--a", "-x"],
        ):
            with self.subTest(argv=argv):
                self.assertIsNone(
                    parse_flags(argv, flags=("--a",), repeated=("--b",), switches=("--c",))
                )
        self.assertEqual(
            parse_flags(["--a", "-x"], flags=("--a",), dash_values=True),
            ({"--a": "-x"}, {}, set()),
        )


class JsonAsValue(RunCase, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.ledgers = Ledgers(self.home / "records" / "invented")
        adopt(self.ledgers, self.body, "2026-12-19T08:00:00Z")
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{self.inside}"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )

    def test_an_item_text_that_reads_json_is_a_value_not_the_switch(self):
        code, out = self.run_cli(
            "item", "read", "--record", "invented", "--id", "G-1", "--text", "--json"
        )
        self.assertEqual(code, 0, out)
        self.assertFalse(out.startswith("{"))
        self.assertIn("G-1 reading v1", out)
        self.assertIn("- Reading: --json", self.body.read_text(encoding="utf-8"))

    def test_the_json_switch_still_asks_for_a_document(self):
        code, out = self.run_cli("item", "show", "--record", "invented", "--id", "G-1", "--json")
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(out)["command"], "symphron item show")

    def test_the_json_switch_before_the_command_is_a_document(self):
        code, out = self.run_cli("--json", "item", "show", "--record", "invented", "--id", "G-1")
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(out)["command"], "symphron item show")
        code, out = self.run_cli("record", "--json", "status")
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(out)["command"], "symphron record status")

    def test_an_invalid_invocation_with_json_as_a_value_is_refused_as_text(self):
        code, out = self.run_cli(
            "item",
            "read",
            "--record",
            "invented",
            "--id",
            "G-1",
            "--text",
            "--json",
            "--bogus",
        )
        self.assertEqual(code, 2)
        self.assertFalse(out.startswith("{"), out)
        self.assertIn("usage:", out)
        code, out = self.run_cli(
            "entry",
            "withdraw",
            "--record",
            "invented",
            "--ledger",
            "words",
            "--message",
            "--json",
            "--bogus",
        )
        self.assertEqual(code, 2)
        self.assertFalse(out.startswith("{"), out)
        self.assertIn("usage:", out)
        for arguments in (
            (
                "destination",
                "set",
                "--record",
                "invented",
                "--message",
                "--json",
                "--none",
                "acknowledgement",
                "--agent",
                "a",
                "--session",
                "s",
            ),
            ("record", "init", "--body", "--json", "--until", "2030-01-01"),
            ("install", "--reply-form", "--json"),
        ):
            with self.subTest(arguments=arguments):
                code, out = self.run_cli(*arguments)
                self.assertEqual(code, 2, out)
                self.assertFalse(out.startswith("{"), out)
                self.assertIn("usage:", out)


class DisplayWidth(unittest.TestCase):
    def test_a_tab_counts_to_the_next_tab_stop_and_escapes_take_no_room(self):
        self.assertEqual(display_width("a\tb"), 9)
        self.assertEqual(display_width("\t"), 8)
        self.assertEqual(display_width("\x1b[31mok\x1b[0m"), 2)
        self.assertEqual(display_width("ab\tc"), 9)


if __name__ == "__main__":
    unittest.main()
