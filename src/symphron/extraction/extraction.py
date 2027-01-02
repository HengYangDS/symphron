"""The extraction primitives every agent's session reader shares."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .. import reading
from .primitives import criteria

TAIL_BYTES = 262_144  # how much of a record's end is searched for the end of a turn


class UnknownFormat(Exception):
    """A record states something the criteria do not know."""


@dataclass(frozen=True)
class Message:
    source: str  # "own", "relayed", "control" or "pending"
    text: str
    sha256: str
    agent: str
    session: str
    message_id: str
    timestamp: str
    evidence: str
    sender: str | None = None
    control: str | None = None
    question: str | None = None
    asked_in: str | None = None  # the id of the tool call that asked, where the record states it
    index: int | None = None  # the position of a form answer among the form's answers
    completed_id: str | None = None  # the completed item's id, where the record reports one


@dataclass
class Read:
    """What one read from a place found: the messages of the lines it read, the lines it could not
    read, the place after them, whether it reached the end of what it reads, and bytes left.
    Messages are told apart from each other and from an earlier read's by `message_id`, so they
    carry no digest."""

    messages: list[Message]
    unreadable_lines: int
    place: dict
    reached_end: bool = True
    remaining: int = 0
    history_added: list[list[str]] = field(default_factory=list)


@dataclass
class Extraction:
    messages: list[Message] = field(default_factory=list)
    counts: Counter = field(default_factory=Counter)
    left_out: Counter = field(default_factory=Counter)  # reason -> user-role records not returned
    unreadable_lines: int = 0
    returned: set = field(default_factory=set, repr=False)  # what identifies each returned message


def context_limit(agent: str) -> int | None:
    """The most characters a hook can put in front of the client's model, when one is known."""
    return criteria(agent).get("context_limit")


def turn_ended(agent: str, record: Path | None, since: str) -> bool | None:
    """Whether the session's record states that a turn ended after `since`, by the last such entry
    near its end; None when the client's criteria name no entry for it or there is no record."""
    mark = criteria(agent).get("turn_end")
    if mark is None or record is None:
        return None
    try:
        start = max(0, record.stat().st_size - TAIL_BYTES)
        with open(record, "rb") as source:
            partial = False
            if start:
                source.seek(start - 1)
                partial = source.read(1) != b"\n"
                source.seek(start)
            lines = source.read().splitlines()
    except OSError, ValueError:
        return None
    if partial:
        lines = lines[1:]  # a tail starting mid-line holds no whole first line
    for line in reversed(lines):
        if mark.encode() not in line:
            continue
        try:
            entry = reading.loads(line.decode("utf-8"))
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("subtype") == mark:
            told, asked = _instant(entry.get("timestamp")), _instant(since)
            if told is None or asked is None:
                return None
            if (told.tzinfo is None) != (asked.tzinfo is None):
                return None
            return told > asked
    return None if start else False


def _instant(stamp: object) -> datetime | None:
    """An ISO 8601 instant, or None when the value is not one."""
    if not isinstance(stamp, str):
        return None
    try:
        return datetime.fromisoformat(stamp)
    except ValueError:
        return None
