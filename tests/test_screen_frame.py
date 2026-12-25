"""The human frame: its lines, alignment, wrapping, colour and non-terminal output."""

import io
import os
import unicodedata
import unittest
from unittest import mock

from symphron.screen import Field, Problem, Result, emit, wrap


class Terminal(io.StringIO):
    """A stream that is a terminal of a given width, with no file descriptor."""

    def __init__(self, columns=None):
        super().__init__()
        self.columns = columns

    def isatty(self):
        return True

    def fileno(self):
        if self.columns is None:
            raise io.UnsupportedOperation("no descriptor")
        return 1


def width(text):
    total = 0
    for char in text:
        if unicodedata.combining(char):
            continue
        total += 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
    return total


def terminal_environment(**values):
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in ("NO_COLOR", "TERM", "COLUMNS")
    }
    env.setdefault("TERM", "xterm-256color")
    env.update(values)
    return env


class Frame(unittest.TestCase):
    def emit_text(self, result, out=None, env=None, as_json=False):
        out = io.StringIO() if out is None else out
        with mock.patch.dict(
            os.environ, terminal_environment() if env is None else env, clear=True
        ):
            code = emit(result, as_json=as_json, out=out)
        return code, out.getvalue()

    def test_an_ok_frame_names_the_command_and_state_then_reasons_and_fields(self):
        result = Result(
            command="symphron record import",
            state="ok",
            reasons=("imported 2 items into invented",),
            fields=(Field("record", "invented"),),
        )
        code, text = self.emit_text(result)
        self.assertEqual(code, 0)
        self.assertEqual(
            text.splitlines(),
            [
                "symphron record import: ok",
                "imported 2 items into invented",
                "record  invented",
            ],
        )

    def test_a_waiting_frame_names_the_next_command(self):
        result = Result(
            command="symphron install",
            state="waiting",
            fields=(Field("codex", "/home/codex.toml — written"),),
            next="symphron install --apply",
        )
        code, text = self.emit_text(result)
        self.assertEqual(code, 0)
        self.assertEqual(
            text.splitlines(),
            [
                "symphron install: waiting",
                "codex  /home/codex.toml — written",
                "next   symphron install --apply",
            ],
        )

    def test_a_refusal_states_the_title_then_evidence_impact_and_fix(self):
        result = Result(
            command="symphron install",
            state="refused",
            problem=Problem(
                title="invalid arguments",
                evidence="--bogus",
                impact="nothing changed",
                fix="usage: symphron install",
            ),
            exit_code=2,
        )
        code, text = self.emit_text(result)
        self.assertEqual(code, 2)
        self.assertEqual(
            text.splitlines(),
            [
                "symphron install: refused",
                "invalid arguments",
                "evidence  --bogus",
                "impact    nothing changed",
                "fix       usage: symphron install",
            ],
        )

    def test_an_empty_evidence_is_left_out_of_the_frame(self):
        result = Result(
            command="symphron item",
            state="refused",
            problem=Problem(
                title="no record named absent", impact="nothing changed", fix="check it"
            ),
            exit_code=1,
        )
        _, text = self.emit_text(result)
        self.assertNotIn("evidence", text)
        self.assertIn("impact  nothing changed", text)

    def test_values_align_two_spaces_after_the_widest_label(self):
        result = Result(
            command="symphron x",
            state="ok",
            fields=(Field("a", "1"), Field("long", "2")),
        )
        _, text = self.emit_text(result)
        self.assertEqual(text.splitlines()[1:], ["a     1", "long  2"])

    def test_details_sit_under_the_value_column(self):
        result = Result(
            command="symphron x",
            state="ok",
            fields=(Field("items", "1", ("first detail", "second detail")),),
        )
        _, text = self.emit_text(result)
        self.assertEqual(
            text.splitlines()[1:],
            ["items  1", "       first detail", "       second detail"],
        )


class Layout(unittest.TestCase):
    def emit_text(self, result, out, env):
        with mock.patch.dict(os.environ, env, clear=True):
            emit(result, as_json=False, out=out)
        return out.getvalue()

    def test_wide_characters_count_as_two_cells_and_values_wrap_to_eighty_columns(self):
        out = Terminal()
        value = "把导出格式改成 CSV，" * 12
        result = Result(command="symphron x", state="ok", fields=(Field("note", value),))
        text = self.emit_text(result, out, terminal_environment())
        lines = text.splitlines()
        self.assertGreater(len(lines), 2)
        for line in lines:
            self.assertLessEqual(width(line), 80, line)
        self.assertTrue(all(line.startswith("      ") for line in lines[2:]))
        wrapped = "".join(line[6:] for line in lines[1:])
        self.assertEqual("".join(wrapped.split()), "".join(value.split()))

    def test_the_terminal_width_is_read_before_columns(self):
        out = Terminal(columns=50)
        value = "word " * 30
        result = Result(command="symphron x", state="ok", fields=(Field("note", value.strip()),))
        with mock.patch("os.get_terminal_size", return_value=os.terminal_size((50, 24))):
            text = self.emit_text(result, out, terminal_environment(COLUMNS="120"))
        self.assertTrue(all(width(line) <= 50 for line in text.splitlines()))

    def test_columns_is_used_when_the_terminal_size_is_unknown(self):
        out = Terminal()
        value = "word " * 30
        result = Result(command="symphron x", state="ok", fields=(Field("note", value.strip()),))
        text = self.emit_text(result, out, terminal_environment(COLUMNS="48"))
        self.assertTrue(all(width(line) <= 48 for line in text.splitlines()))
        self.assertGreater(len(text.splitlines()), 2)
        wrapped = "".join(line[6:] for line in text.splitlines()[1:])
        self.assertEqual("".join(wrapped.split()), "".join(value.split()))

    def test_a_space_right_after_the_width_breaks_the_line_there(self):
        out = Terminal()
        value = "x" * 10 + " " + "y" * 10 + " zzz"
        result = Result(command="symphron x", state="ok", fields=(Field("note", value),))
        text = self.emit_text(result, out, terminal_environment(COLUMNS="27"))
        self.assertEqual(
            text.splitlines()[1:],
            ["note  " + "x" * 10 + " " + "y" * 10, "      zzz"],
        )

    def test_a_narrow_terminal_stacks_each_label_above_its_value(self):
        out = Terminal()
        result = Result(
            command="symphron x",
            state="ok",
            fields=(Field("note", "a value long enough to wrap"),),
        )
        text = self.emit_text(result, out, terminal_environment(COLUMNS="25"))
        lines = text.splitlines()
        self.assertEqual(lines[1], "note")
        self.assertTrue(lines[2].startswith("a value"))

    def test_a_pipe_gets_no_escape_and_no_wrapping(self):
        out = io.StringIO()
        value = "把导出格式改成 CSV，" * 20
        result = Result(command="symphron x", state="ok", fields=(Field("note", value),))
        text = self.emit_text(result, out, terminal_environment(COLUMNS="30"))
        self.assertNotIn("\x1b", text)
        self.assertEqual(text.splitlines()[1], "note  " + value)


class Colour(unittest.TestCase):
    def emit_text(self, out, env):
        result = Result(command="symphron x", state="ok")
        with mock.patch.dict(os.environ, env, clear=True):
            emit(result, as_json=False, out=out)
        return out.getvalue()

    def test_a_colour_capable_terminal_colours_the_state_word(self):
        text = self.emit_text(Terminal(), terminal_environment())
        self.assertIn("\x1b[", text)
        self.assertIn("ok", text)

    def test_no_color_removes_colour(self):
        text = self.emit_text(Terminal(), terminal_environment(NO_COLOR="1"))
        self.assertNotIn("\x1b", text)

    def test_a_dumb_terminal_removes_colour(self):
        text = self.emit_text(Terminal(), terminal_environment(TERM="dumb"))
        self.assertNotIn("\x1b", text)

    def test_a_pipe_gets_no_colour(self):
        text = self.emit_text(io.StringIO(), terminal_environment())
        self.assertNotIn("\x1b", text)

    def test_no_color_set_to_empty_removes_colour(self):
        text = self.emit_text(Terminal(), terminal_environment(NO_COLOR=""))
        self.assertNotIn("\x1b", text)


class WrapAtWidthOne(unittest.TestCase):
    def test_a_wide_character_at_width_one_adds_no_empty_line(self):
        self.assertEqual(wrap("漢", 1), ["漢"])
        self.assertEqual(wrap("ab漢", 1), ["a", "b", "漢"])


if __name__ == "__main__":
    unittest.main()
