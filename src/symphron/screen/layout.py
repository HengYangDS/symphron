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


def clean(text):
    """The text with each lone surrogate and each control character other than newline and tab
    written as U+FFFD, the cell it prints in; the text stored or shown never moves the cursor."""
    return "".join(
        "\ufffd"
        if 0xD800 <= ord(char) <= 0xDFFF
        or (unicodedata.category(char) == "Cc" and char not in "\n\t")
        else char
        for char in text
    )


def display_width(text, column=0):
    return sum(width for _, width in _cells(text, column))


def _cells(text, column=0):
    """(end index, width) of each visible character or escape sequence in text, from the column
    the text starts at. A tab reaches the next tab stop, a combining mark, a variation selector,
    a zero-width joiner and the character it joins take no room, and a terminal escape sequence
    takes none."""
    index, joined = 0, False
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
    if unicodedata.combining(char) or category in ("Mn", "Me", "Cf"):
        return 0
    if category == "Cc":
        return 0 if char == "\n" else 1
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


def wrap(text, width, column=0):
    if width is None:
        return text.split("\n")
    lines = []
    for paragraph in text.split("\n"):
        lines.extend(_wrap_paragraph(paragraph, width, column))
    return lines


def _wrap_paragraph(paragraph, width, column=0):
    if not paragraph:
        return [""]
    remaining = paragraph
    if display_width(remaining, column) > width:
        remaining = paragraph.lstrip()
    lines = []
    while remaining and display_width(remaining, column) > width:
        cut = _break_at(remaining, width, column)
        lines.append(remaining[:cut].rstrip())
        remaining = remaining[cut:].lstrip()
    if remaining:
        lines.append(remaining)
    return lines or [""]


def _break_at(text, width, column=0):
    total = 0
    cut = 0
    for index, char_width in _cells(text, column):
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
        value_lines = wrap(field.value, value_width, column)
        lines.append(field.label + padding + value_lines[0])
        indent = " " * column
        for rest in value_lines[1:]:
            lines.append(indent + rest)
        for detail in field.details:
            for detail_line in wrap(detail, value_width, column):
                lines.append(indent + detail_line)
    return lines


def frame(result, out):
    env = os.environ
    terminal = is_terminal(out)
    width = terminal_width(out, env) if terminal else None
    state = result.state
    if colour_enabled(out, env):
        state = f"{_STATE_COLOURS[state]}{state}{_RESET}"
    lines = [f"{clean(result.command)}: {state}"]
    for reason in result.reasons:
        lines.extend(wrap(clean(reason), width))
    fields = [
        Field(
            clean(field.label),
            clean(field.value),
            tuple(clean(d) for d in field.details),
        )
        for field in result.fields
    ]
    if result.state == "refused":
        problem = result.problem
        lines.extend(wrap(clean(problem.title), width))
        candidates = (
            ("evidence", problem.evidence),
            ("impact", problem.impact),
            ("fix", problem.fix),
        )
        fields = [Field(label, clean(value)) for label, value in candidates if value]
    elif result.next:
        fields.append(Field("next", clean(result.next)))
    lines.extend(render_fields(fields, width))
    return "\n".join(lines) + "\n"
