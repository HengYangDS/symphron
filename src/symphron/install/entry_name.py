"""Naming a hook entry by the program it runs. An entry's command can be a whole shell line, a
thousand characters long and not the check's to print, so it is named by the first program in it
and nothing else. An entry the check cannot name by a program is named by the variable its first
token sets, when it sets one, and otherwise `a command`."""

from __future__ import annotations

import re
import shlex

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
        "export",
        "nohup",
        "sudo",
        "time",
        "nice",
    }
)
# Builtins whose next word is an operand, not a program this line runs.
OPERAND_WORDS = frozenset({"cd", "pushd", "popd", "source", "."})
PROGRAM = re.compile(r"[A-Za-z0-9._+-]+")


def program(command: str) -> str:
    """The name of the first program a hook entry runs, as its last path segment, without the rest
    of any token."""
    try:
        tokens = shlex.split(command)
    except ValueError:
        tokens = None
    skip_operand = False
    for token in tokens or ():
        if skip_operand:
            skip_operand = False
            continue
        if token in KEYWORDS or token.startswith("-"):
            continue
        if token in OPERAND_WORDS:
            skip_operand = True
            continue
        head = token.strip("'\"")
        before, equals, _ = head.partition("=")
        if equals and before.isidentifier():
            continue  # NAME=value, a variable the line sets rather than a program it runs
        name = head.replace("\\", "/").rsplit("/", 1)[-1]
        if PROGRAM.fullmatch(name):
            return name[:80]
        break  # the command word cannot be named; never name one of its arguments instead
    # a line whose quoting cannot be parsed names no program: its words may belong to a quoted
    # value, so only the variable its very first word sets can be named
    first = tokens[:1] if tokens else command.split()[:1]
    if first:
        before, equals, _ = first[0].strip("'\"").partition("=")
        if equals and before.isidentifier():
            return before[:80]
    return "a command"
