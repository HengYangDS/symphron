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
# Options of a shell keyword that take the next word as their value, the options known to take
# none, and the keywords whose next plain word is an operand rather than a program.
OPTION_OPERANDS = {
    "sudo": {"-C", "-D", "-g", "-h", "-p", "-R", "-r", "-T", "-t", "-U", "-u"},
    "nice": {"-n"},
    "env": {"-u", "-C", "-S", "--unset", "--chdir", "--split-string"},
    "timeout": {"-k", "-s", "--kill-after", "--signal"},
    "exec": {"-a"},
    "time": {"-f", "-o"},
}
OPTION_FLAGS = {
    "sudo": {
        "-A",
        "-b",
        "-B",
        "-E",
        "-e",
        "-H",
        "-i",
        "-k",
        "-K",
        "-l",
        "-n",
        "-P",
        "-S",
        "-s",
        "-v",
        "-V",
    },
    "nice": set(),
    "env": {"-i", "-0", "-v", "--ignore-environment", "--null", "--debug"},
    "timeout": {"--foreground", "--preserve-status", "-v", "--verbose"},
    "cd": {"-L", "-P", "-e", "-@"},
    "pushd": {"-n"},
    "popd": {"-n"},
    "source": set(),
    ".": set(),
    "exec": {"-c", "-l"},
    "time": {"-p", "--portability"},
    "command": {"-p", "-v", "-V"},
    "nohup": set(),
}
OPERAND_WORDS = frozenset({"cd", "pushd", "popd", "source", ".", "timeout"})
REDIRECT = re.compile(r"^(?:\d+|\{\w+\})?(>>|<<<|<<-|<<|<>|<&|>&|>\||&>>|&>|<|>)")
REDIRECT_OPERANDS = frozenset(
    {"<", ">", ">>", "<>", ">|", "&>", "&>>", "<<", "<<<", "<<-", ">&", "<&"}
)
PROGRAM = re.compile(r"[A-Za-z0-9._+-]+")


def _after_keyword(tokens: list[str], index: int, token: str) -> int | None:
    """The index after a keyword's options and its operand word; None when an option's value
    cannot be told apart from a program name, so no program is named."""
    if token in ("case", "esac", "export", "exit", "false", "for", "in", "set", "trap", "true"):
        return None
    operands, flags = OPTION_OPERANDS.get(token, set()), OPTION_FLAGS.get(token, set())
    while index < len(tokens):
        word = tokens[index]
        if token == "env":
            if word in ("-S", "--split-string") or word.startswith("--split-string="):
                return None
            if "=" in word and word.split("=", 1)[0].isidentifier():
                index += 1
                continue
        if not word.startswith("-") or word == "-":
            break
        if word in operands:
            index += 2
            continue
        if word in flags or (word.startswith("--") and "=" in word):
            index += 1
            continue
        if word == "--":
            index += 1
            break
        return None
    if token in OPERAND_WORDS and index < len(tokens):
        index += 1
    return index


def program(command: str) -> str:
    """The name of the first program a hook entry runs, as its last path segment, without the rest
    of any token."""
    try:
        tokens = shlex.split(command)
    except ValueError:
        tokens = None
    index = 0
    ordered = list(tokens or ())
    while index < len(ordered):
        token = ordered[index]
        if token in KEYWORDS or token in OPERAND_WORDS:
            moved = _after_keyword(ordered, index + 1, token)
            if moved is None:
                break
            index = moved
            continue
        if token.startswith("-"):
            index += 1
            continue
        if (redirect := REDIRECT.match(token)) is not None:
            separate = redirect.group(1) in REDIRECT_OPERANDS and redirect.end() == len(token)
            index += 2 if separate else 1
            continue
        head = token.strip("'\"")
        before, equals, _ = head.partition("=")
        if equals and before.isidentifier():
            index += 1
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
