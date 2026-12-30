"""Eighth audit: screen, delivery and CLI fixes — display width of controls and tabs, ANSI from
stored text, the changes budget in characters, the Codex clear start and the `--json` count."""

import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_hook_limit import HookLimit

from symphron import screen
from symphron.delivery import hook
from symphron.record import read
from symphron.screen import Result
from symphron.screen import layout as screen_layout


class StoredEscapes(unittest.TestCase):
    def test_a_pipe_carries_no_escape_from_a_value(self):
        out = io.StringIO()
        result = Result(command="symphron x", fields=(screen.Field("note", "a\x1b[2Jb"),))
        screen.emit(result, out=out)
        self.assertNotIn("\x1b", out.getvalue())

    def test_a_terminal_value_does_not_move_the_cursor(self):
        class Terminal(io.StringIO):
            def isatty(self):
                return True

        out = Terminal()
        result = Result(command="symphron x", fields=(screen.Field("note", "a\x1b[2Jb\x1b[1;1Hc"),))
        with mock.patch.dict(os.environ, {"TERM": "xterm"}, clear=False):
            screen.emit(result, out=out)
        text = out.getvalue()
        self.assertNotIn("\x1b[2J", text)
        self.assertNotIn("\x1b[1;1H", text)


class Widths(unittest.TestCase):
    def test_a_control_character_has_the_width_it_prints(self):
        self.assertEqual(screen_layout.display_width("a\rb"), 3)
        lines = screen_layout.wrap("a" * 72 + "\r" * 5, 74)
        self.assertTrue(all(screen_layout.display_width(line) <= 74 for line in lines), lines)

    def test_a_tab_measures_from_the_value_column(self):
        lines = screen_layout.render_fields((screen.Field("note", "a" * 70 + "\t" + "b"),), 80)
        self.assertTrue(all(screen_layout.display_width(line) <= 80 for line in lines), lines)


class CodexClear(HookLimit):
    def test_a_clear_start_projects_nothing(self):
        out = hook.handle_codex(
            {
                "hook_event_name": "SessionStart",
                "session_id": "s-1",
                "source": "clear",
                "cwd": str(self.home),
            },
            self.home,
        )
        self.assertIsNone(out)


class ChangesBudget(HookLimit):
    def test_changed_readings_fit_by_characters_not_units(self):
        self.declare(4000, tasks=60)
        self.context()
        for n in range(41, 61):
            read(
                self.ledgers,
                self.body,
                id=f"T-{n}",
                text="😀" * 110,
                by={"person": True},
                now="2026-12-19T08:05:00Z",
            )
        context = self.context()
        shown = [f"- T-{n} " in context or f"- T-{n}\n" in context for n in range(41, 61)]
        self.assertTrue(all(shown), context[:2000])


class JsonSwitch(unittest.TestCase):
    def test_a_json_text_value_and_the_switch_are_not_a_duplicate(self):
        home = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(home, ignore_errors=True))
        with mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(home)}):
            from symphron.cli import main

            code = main(
                [
                    "item",
                    "read",
                    "--record",
                    "R",
                    "--id",
                    "G-1",
                    "--text",
                    "--json",
                    "--json",
                ]
            )
        self.assertNotEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
