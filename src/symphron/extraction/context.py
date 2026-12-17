"""The last assistant turn before one message of a Claude Code transcript, for the judge sidecar:
its shown text blocks and the questions of its control calls, joined and cut to a limit. This is
context only: the transcript is read, nothing is stored.

The transcript is read from its end, because the judge asks about the message a turn has just
stored, which sits near the end of a session record that may hold hundreds of megabytes; reading
from the start made the cost grow with the session and used up the hook's time."""

from __future__ import annotations

import os
import time
from pathlib import Path

from .. import reading
from .extraction import _criteria

BLOCK = 1 << 20  # bytes read from the end at a time


def _lines_from_the_end(handle):
    """The lines of a binary file, last first, reading `BLOCK` bytes at a time from its end; a
    line longer than a block is gathered whole before it is given. A file that ends with a newline
    gives an empty line first, and an empty file gives one empty line; callers skip blank lines."""
    position = handle.seek(0, os.SEEK_END)
    partial = b""
    while position > 0:
        size = min(BLOCK, position)
        position -= size
        handle.seek(position)
        lines = (handle.read(size) + partial).split(b"\n")
        partial = lines[0]  # may continue in the block before this one
        yield from reversed(lines[1:])
    yield partial


def _shown(record: dict, unshown: set, synthetic: set, controls: dict) -> str | None:
    """What the person saw of one assistant record: its text blocks and the questions of its
    control calls, joined; None when it showed nothing."""
    message = record.get("message") if isinstance(record.get("message"), dict) else {}
    if any(record.get(flag) for flag in unshown) or message.get("model") in synthetic:
        return None
    content = message.get("content")
    parts = []
    for block in content if isinstance(content, list) else []:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "text" and isinstance(block.get("text"), str):
            text = block["text"].strip()
            if text:
                parts.append(text)
        elif block.get("type") == "tool_use" and block.get("name") in controls:
            control = controls[block["name"]]
            asked = block.get("input") or {}
            if control["shape"] == "form":
                for item in asked.get(control["questions"]) or []:
                    if isinstance(item, dict) and item.get(control["question"]):
                        parts.append(str(item[control["question"]]))
            elif asked.get(control["question"]):
                parts.append(str(asked[control["question"]]))
    return "\n".join(parts) if parts else None


def _previous(
    transcript: Path, message_id: str, limit: int, deadline: float | None = None
) -> str | None:
    criteria = _criteria("claude-code")
    unshown = set(criteria["assistant"]["unshown_flags"])
    synthetic = set(criteria["assistant"]["unshown_models"])
    controls = {c["tool"]: c for c in criteria["control"]}
    if deadline is not None and time.monotonic() >= deadline:
        return None
    try:
        handle = open(transcript, "rb")  # noqa: SIM115 - opened first so that a missing file is one branch
    except OSError:
        return None  # the transcript is gone or unreadable: no context, and no failure
    found = False
    with handle:
        for line in _lines_from_the_end(handle):
            if deadline is not None and time.monotonic() >= deadline:
                return None  # past the time it may take: no context rather than a late turn
            if not line.strip():
                continue
            try:
                record = reading.loads(line.decode("utf-8"))
            except ValueError, RecursionError:
                continue
            if not isinstance(record, dict):
                continue
            if not found:
                # a message sent while the agent worked is stored from an attachment record, so
                # the id alone names the message whatever the record's type
                found = record.get("uuid") == message_id
                continue
            if record.get("type") == "assistant":
                shown = _shown(record, unshown, synthetic, controls)
                if shown:
                    return shown[:limit]
    return None


def claude_code_previous_message(
    transcript: Path, message_id: str, limit: int, deadline: float | None = None
) -> str | None:
    """The last assistant turn before the message `message_id`, cut to `limit` characters; None
    when the transcript does not hold the message, no assistant turn precedes it, or `deadline`
    (a `time.monotonic()` value) has passed."""
    return _previous(transcript, message_id, limit, deadline)
