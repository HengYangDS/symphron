"""The human frame: label alignment, display-width wrapping and terminal colour."""

import os
import unicodedata
from dataclasses import dataclass

DEFAULT_WIDTH = 80
VALUE_ROOM = 20
_STATE_COLOURS = {"ok": "\x1b[32m", "waiting": "\x1b[33m", "refused": "\x1b[31m"}
_RESET = "\x1b[0m"


@dataclass(frozen=True)
class Field:
    label: str
    value: str
    details: tuple = ()


def display_width(text):
    return sum(width for _, width in _cells(text))


def _cells(text):
    """(end index, width) of each visible character or escape sequence in text. A tab reaches the
    next tab stop, a combining mark, a variation selector, a zero-width joiner and the character
    it joins, and a terminal escape sequence take no room."""
    index, column, joined = 0, 0, False
    while index < len(text):
        char = text[index]
        if char == "\x1b" and text[index + 1 : index + 2] == "[":
            end = index + 2
            while end < len(text) and not "@" <= text[end] <= "~":
                end += 1
            index = min(end + 1, len(text))
            yield index, 0
            continue
        if char == "\u200d":
            joined = True
            index += 1
            yield index, 0
            continue
        width = 0 if joined else (8 - column % 8 if char == "\t" else _char_width(char))
        joined = False
        column += width
        index += 1
        yield index, width


def _char_width(char):
    category = unicodedata.category(char)
    if unicodedata.combining(char) or category in ("Mn", "Me", "Cf", "Cc"):
        return 0
    return 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1


def is_terminal(out):
    try:
        return bool(out.isatty())
    except AttributeError, OSError, ValueError:
        return False


def terminal_width(out, env):
    try:
        columns = os.get_terminal_size(out.fileno()).columns
    except AttributeError, OSError, ValueError:
        columns = 0
    if columns > 0:
        return columns
    try:
        columns = int(env.get("COLUMNS", ""))
    except ValueError:
        return DEFAULT_WIDTH
    return columns if columns > 0 else DEFAULT_WIDTH


def colour_enabled(out, env):
    return is_terminal(out) and "NO_COLOR" not in env and env.get("TERM") != "dumb"


def wrap(text, width):
    if width is None:
        return text.split("\n")
    lines = []
    for paragraph in text.split("\n"):
        lines.extend(_wrap_paragraph(paragraph, width))
    return lines


def _wrap_paragraph(paragraph, width):
    if not paragraph:
        return [""]
    remaining = paragraph
    if display_width(remaining) > width:
        remaining = paragraph.lstrip()
    lines = []
    while remaining and display_width(remaining) > width:
        cut = _break_at(remaining, width)
        lines.append(remaining[:cut].rstrip())
        remaining = remaining[cut:].lstrip()
    if remaining:
        lines.append(remaining)
    return lines or [""]


def _break_at(text, width):
    total = 0
    cut = 0
    for index, char_width in _cells(text):
        if total + char_width > width:
            break
        total += char_width
        cut = index
    if cut == 0:
        return 1
    if cut < len(text) and text[cut] == " ":
        return cut
    space = text.rfind(" ", 0, cut)
    return space if space > 0 else cut


def render_fields(fields, width):
    if not fields:
        return []
    column = max(display_width(field.label) for field in fields) + 2
    stacked = width is not None and width - column < VALUE_ROOM
    lines = []
    for field in fields:
        if stacked:
            lines.extend(wrap(field.label, width))
            lines.extend(wrap(field.value, width))
            for detail in field.details:
                lines.extend(wrap(detail, width))
            continue
        padding = " " * (column - display_width(field.label))
        value_width = None if width is None else width - column
        value_lines = wrap(field.value, value_width)
        lines.append(field.label + padding + value_lines[0])
        indent = " " * column
        for rest in value_lines[1:]:
            lines.append(indent + rest)
        for detail in field.details:
            for detail_line in wrap(detail, value_width):
                lines.append(indent + detail_line)
    return lines


def frame(result, out):
    env = os.environ
    terminal = is_terminal(out)
    width = terminal_width(out, env) if terminal else None
    state = result.state
    if colour_enabled(out, env):
        state = f"{_STATE_COLOURS[state]}{state}{_RESET}"
    lines = [f"{result.command}: {state}"]
    for reason in result.reasons:
        lines.extend(wrap(reason, width))
    fields = list(result.fields)
    if result.state == "refused":
        problem = result.problem
        lines.extend(wrap(problem.title, width))
        candidates = (
            ("evidence", problem.evidence),
            ("impact", problem.impact),
            ("fix", problem.fix),
        )
        fields = [Field(label, value) for label, value in candidates if value]
    elif result.next:
        fields.append(Field("next", result.next))
    lines.extend(render_fields(fields, width))
    return "\n".join(lines) + "\n"
