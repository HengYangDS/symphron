"""Naming a hook entry by the program it runs. An entry's command can be a whole shell line, a
thousand characters long and not the check's to print, so it is named by the first program in it
and nothing else. An entry the check cannot name by a program is named by its own first word."""

from __future__ import annotations

import re

# The words a shell line carries that are not the program it runs.
KEYWORDS = frozenset(
    {
        "if",
        "then",
        "else",
        "elif",
        "fi",
        "case",
        "esac",
        "for",
        "while",
        "until",
        "do",
        "done",
        "in",
        "{",
        "}",
        "(",
        ")",
        "[",
        "]",
        "[[",
        "]]",
        "!",
        ";",
        "&&",
        "||",
        "|",
        "&",
        ":",
        "exec",
        "env",
        "command",
        "trap",
        "set",
        "exit",
        "true",
        "false",
    }
)
PROGRAM = re.compile(r"[A-Za-z0-9._+-]+")


def program(command: str) -> str:
    """The name of the first program a hook entry runs, as its last path segment."""
    tokens = command.split()
    for token in tokens:
        if token in KEYWORDS or token.startswith("-"):
            continue
        head = token.strip("'\"")
        before, equals, after = head.partition("=")
        if equals and "/" not in before and after[:1] not in ("'", '"'):
            continue  # NAME=value, a variable the line sets rather than a program it runs
        name = head.replace("\\", "/").rsplit("/", 1)[-1]
        if PROGRAM.fullmatch(name):
            return name[:80]
    return (tokens[0] if tokens else "")[:80]
