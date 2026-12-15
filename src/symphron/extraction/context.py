"""The last assistant turn before one message of a Claude Code transcript, for the judge sidecar:
its shown text blocks and the questions of its control calls, joined and cut to a limit. This is
context only: the transcript is read, nothing is stored."""

from __future__ import annotations

import json
from pathlib import Path

from .extraction import _criteria


def _previous(transcript: Path, message_id: str, limit: int) -> str | None:
    criteria = _criteria("claude-code")
    unshown = set(criteria["assistant"]["unshown_flags"])
    synthetic = set(criteria["assistant"]["unshown_models"])
    controls = {c["tool"]: c for c in criteria["control"]}
    last = None
    try:
        lines = open(transcript, "rb")  # noqa: SIM115 - opened first so that a missing file is one branch
    except OSError:
        return None  # the transcript is gone or unreadable: no context, and no failure
    with lines:
        for line in lines:
            if not line.strip():
                continue
            try:
                record = json.loads(line.decode("utf-8"))
            except (ValueError, RecursionError):
                continue
            if not isinstance(record, dict):
                continue
            if record.get("type") == "user" and record.get("uuid") == message_id:
                return last
            if record.get("type") != "assistant":
                continue
            message = record.get("message") if isinstance(record.get("message"), dict) else {}
            if any(record.get(flag) for flag in unshown) or message.get("model") in synthetic:
                continue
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
            if parts:
                last = "\n".join(parts)[:limit]
    return None


def claude_code_previous_message(transcript: Path, message_id: str, limit: int) -> str | None:
    """The last assistant turn before the message `message_id`, cut to `limit` characters; None
    when the transcript does not hold the message or no assistant turn precedes it."""
    return _previous(transcript, message_id, limit)
