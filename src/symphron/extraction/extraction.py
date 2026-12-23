"""The extraction primitives every agent's session reader shares."""

from __future__ import annotations

import functools
import hashlib
import json
import sqlite3
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

from .. import reading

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


@dataclass
class Extraction:
    messages: list[Message] = field(default_factory=list)
    counts: Counter = field(default_factory=Counter)
    left_out: Counter = field(default_factory=Counter)  # reason -> user-role records not returned
    unreadable_lines: int = 0
    returned: set = field(default_factory=set, repr=False)  # what identifies each returned message


def _stops_on_an_unexpected_shape(extract):
    """A record whose shape the code does not expect stops the run, like a value the criteria
    do not know."""

    @functools.wraps(extract)
    def run(path: Path, *more, **named):
        try:
            return extract(path, *more, **named)
        except (
            AttributeError,
            IndexError,
            KeyError,
            RecursionError,
            TypeError,
            ValueError,
            sqlite3.Error,
        ) as error:
            raise UnknownFormat(
                f"a record has a shape this extraction does not expect "
                f"({type(error).__name__}: {error})"
            ) from error

    return run


@functools.cache
def _criteria(name: str) -> dict:
    source = resources.files("symphron") / "criteria" / f"{name}.toml"
    return tomllib.loads(source.read_text(encoding="utf-8"))


def context_limit(agent: str) -> int | None:
    """The most characters a hook can put in front of the client's model, when one is known."""
    return _criteria(agent).get("context_limit")


def turn_ended(agent: str, record: Path | None, since: str) -> bool | None:
    """Whether the session's record states that a turn ended after `since`, by the last such entry
    near its end; None when the client's criteria name no entry for it or there is no record."""
    mark = _criteria(agent).get("turn_end")
    if mark is None or record is None:
        return None
    try:
        with open(record, "rb") as source:
            source.seek(max(0, record.stat().st_size - TAIL_BYTES))
            lines = source.read().splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        if mark.encode() not in line:
            continue
        try:
            entry = reading.loads(line.decode("utf-8"))
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("subtype") == mark:
            return str(entry.get("timestamp"))[:19] > since[:19]
    return False


def _still_there(path: Path, offset: int, last_length: int, last_sha256: str, size: int) -> bool:
    """Whether the record still holds, where a read stopped, the line it read last."""
    if not offset:
        return True
    if size < offset:
        return False
    with open(path, "rb") as record:
        record.seek(offset - last_length)
        line = record.read(last_length)
    return hashlib.sha256(line).hexdigest() == last_sha256


def _records(path: Path, result: Extraction):
    """The JSON records of a session file, one per line feed, in UTF-8. A line that is not UTF-8,
    not JSON, nested too deep to parse or not an object is counted, not guessed."""
    with open(path, "rb") as lines:
        for line in lines:
            if not line.strip():
                continue
            try:
                record = reading.loads(line.decode("utf-8"))
            except ValueError, RecursionError:
                record = None
            if isinstance(record, dict):
                yield record
            else:
                result.unreadable_lines += 1


def _tool_results(record: dict, markers) -> dict[str, bool]:
    """The tool results a user record carries, by call id: whether each is an error holding one of
    the markers of a call refused before it ran, so that nothing it carried was shown."""
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if record.get("type") != "user" or not isinstance(content, list):
        return {}
    found = {}
    for block in content:
        if not (
            isinstance(block, dict)
            and block.get("type") == "tool_result"
            and block.get("tool_use_id")
        ):
            continue
        refused = False
        if block.get("is_error"):
            said = block.get("content")
            said = said if isinstance(said, str) else json.dumps(said, ensure_ascii=False)
            refused = any(marker in said for marker in markers)
        found[block["tool_use_id"]] = refused
    return found


def _keep(
    result: Extraction,
    agent: str,
    session: str,
    message_id: str,
    timestamp: str,
    source: str,
    text: str,
    evidence: str,
    *,
    unique=None,
    **more,
) -> None:
    """Return a message. `unique` is what identifies it where the record id alone does;
    otherwise the record id, its time and, for an answer of a form, its question do."""
    if not all(isinstance(value, str) and value for value in (session, message_id, timestamp)):
        raise UnknownFormat(
            f"{agent} message {message_id!r} lacks an id, a session or a time, "
            "so it cannot be cited"
        )
    identity = unique or (session, message_id, timestamp, more.get("question"))
    if identity in result.returned:
        raise UnknownFormat(f"{agent} message {message_id!r} would be returned twice")
    result.returned.add(identity)
    result.counts[source] += 1
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    result.messages.append(
        Message(source, text, digest, agent, session, message_id, timestamp, evidence, **more)
    )


def _mark(record: dict, content) -> str:
    """What tells a record that the client wrote again: the same id, time and content. The id alone
    does not, for one message may stand in a record at two times."""
    told = json.dumps([record.get("uuid"), record.get("timestamp"), content], sort_keys=True)
    return hashlib.sha256(told.encode("utf-8")).hexdigest()[:16]


def _leave_out(result: Extraction, reason: str) -> None:
    """Count a user-role record that is not returned, under its reason; `counts["other"]` is
    their total."""
    result.left_out[reason] += 1
    result.counts["other"] += 1


def _joined_text(parts) -> str:
    """The text of the parts that hold one; a part whose text is not a string holds none."""
    return "".join(
        part["text"]
        for part in parts or []
        if isinstance(part, dict) and isinstance(part.get("text"), str)
    )
