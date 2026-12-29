"""The screen surface: one result value, presented as a human frame or a JSON document."""

import errno
import json
import os
import sys
import unicodedata
from dataclasses import dataclass

from .flags import asks_json, parse_flags
from .layout import Field, display_width, frame, wrap

SCHEMA_VERSION = 1
STATES = ("ok", "waiting", "refused")
DEFAULT_FIX = "fix the fault named above, then run the command again"

__all__ = [
    "Field",
    "Problem",
    "Result",
    "SCHEMA_VERSION",
    "asks_json",
    "display_width",
    "emit",
    "emit_hook",
    "emit_text",
    "parse_flags",
    "refuse",
    "refuse_fault",
    "refuse_usage",
    "wrap",
]


@dataclass(frozen=True)
class Problem:
    title: str
    evidence: str = ""
    impact: str = ""
    fix: str = ""


@dataclass(frozen=True)
class Result:
    command: str
    state: str = "ok"
    reasons: tuple = ()
    fields: tuple = ()
    next: str | None = None
    problem: Problem | None = None
    keys: tuple = ()
    exit_code: int = 0

    def __post_init__(self):
        if self.state not in STATES:
            raise ValueError(f"unknown state {self.state!r}; expected one of {', '.join(STATES)}")
        if self.state == "refused":
            if self.problem is None:
                raise ValueError("a refused result needs a problem")
            if self.exit_code == 0:
                raise ValueError("a refused result needs a non-zero exit code")
        else:
            if self.problem is not None:
                raise ValueError("only a refused result carries a problem")
            if self.exit_code != 0:
                raise ValueError("a result that is not refused exits zero")


HEADER_KEYS = ("schema_version", "ok", "state", "command")


def document(result):
    payload = {
        "schema_version": SCHEMA_VERSION,
        "ok": result.state != "refused",
        "state": result.state,
        "command": result.command,
    }
    for key, _ in result.keys:
        if key in (*HEADER_KEYS, "problem"):
            raise ValueError(f"the document key {key!r} is reserved by the header")
    if result.state == "refused":
        problem = result.problem
        payload["problem"] = {
            "title": problem.title,
            "evidence": problem.evidence,
            "impact": problem.impact,
            "fix": problem.fix,
        }
    else:
        for key, value in result.keys:
            payload[key] = value
    return payload


def emit(result, *, as_json=False, out=None):
    out = sys.stdout if out is None else out
    if as_json:
        text = json.dumps(document(result), indent=2, ensure_ascii=False) + "\n"
    else:
        text = frame(result, out)
    _write_text(out, text)
    return result.exit_code


def emit_text(text, out=None):
    out = sys.stdout if out is None else out
    _write_text(out, text)


def refuse(command, problem, *, exit_code=1, as_json=False, out=None):
    result = Result(command=command, state="refused", problem=problem, exit_code=exit_code)
    return emit(result, as_json=as_json, out=out)


def refuse_usage(command, argv, usage, *, as_json=False, out=None):
    problem = Problem(
        title="invalid arguments",
        evidence=" ".join(argv) or "(no arguments)",
        impact="nothing changed",
        fix=usage,
    )
    return refuse(command, problem, exit_code=2, as_json=as_json, out=out)


def refuse_fault(command, fault, impact, *, as_json=False, out=None):
    stated = getattr(fault, "impact", None) or impact
    fix = getattr(fault, "fix", None) or DEFAULT_FIX
    problem = Problem(title=str(fault), impact=stated, fix=fix)
    return refuse(command, problem, exit_code=1, as_json=as_json, out=out)


def emit_hook(output, out=None):
    if not output:
        return
    out = sys.stdout if out is None else out
    try:
        _write_text(out, json.dumps(output, indent=2, ensure_ascii=False) + "\n")
    except Exception:
        # a hook output that cannot be printed still must not block the turn
        pass


def _encodable(text):
    """The text with each lone surrogate and each control character other than newline, tab and a
    terminal escape sequence written as U+FFFD, so every stream can take it and no value moves the
    cursor."""
    out, index = [], 0
    while index < len(text):
        char = text[index]
        if char == "\x1b" and text[index + 1 : index + 2] == "[":
            end = index + 2
            while end < len(text) and not "@" <= text[end] <= "~":
                end += 1
            stop = min(end + 1, len(text))
            out.append(text[index:stop])
            index = stop
            continue
        if 0xD800 <= ord(char) <= 0xDFFF or (
            unicodedata.category(char) == "Cc" and char not in "\n\t"
        ):
            out.append("\ufffd")
        else:
            out.append(char)
        index += 1
    return "".join(out)


def _write_text(out, text):
    """Write whole text to a stream; a reader that closed the pipe is not an error, and a lone
    surrogate is written as U+FFFD."""
    if out is None:
        return
    text = _encodable(text)
    binary = getattr(out, "buffer", None)
    try:
        if binary is None:
            out.write(text)
            out.flush()
            return
        out.flush()
        binary.write(text.encode("utf-8"))
        binary.flush()
    except OSError as error:
        if not isinstance(error, BrokenPipeError) and error.errno != errno.EPIPE:
            raise
        _silence_pipe(out)


def _silence_pipe(out):
    """Point the stream's descriptor at the null device, so the interpreter's last flush does
    not report the closed pipe a second time."""
    try:
        descriptor = out.fileno()
        null = os.open(os.devnull, os.O_WRONLY)
    except AttributeError, OSError, ValueError:
        return
    try:
        os.dup2(null, descriptor)
    except OSError:
        pass
    finally:
        os.close(null)
