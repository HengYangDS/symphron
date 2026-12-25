"""The extraction primitives every agent's session reader shares: the criteria files, the record
lines and places, the shape guard, and the ways a message is kept or left out."""

from __future__ import annotations

import functools
import hashlib
import json
import sqlite3
import tomllib
from importlib import resources
from pathlib import Path
from typing import TYPE_CHECKING

from .. import reading

if TYPE_CHECKING:
    from .extraction import Extraction


def stops_on_an_unexpected_shape(extract):
    """A record whose shape the code does not expect stops the run, like a value the criteria
    do not know."""
    from .extraction import UnknownFormat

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
def criteria(name: str) -> dict:
    """The criteria file of one agent, read once per process."""
    source = resources.files("symphron") / "criteria" / f"{name}.toml"
    return tomllib.loads(source.read_text(encoding="utf-8"))


def still_there(path: Path, offset: int, last_length: int, last_sha256: str, size: int) -> bool:
    """Whether the record still holds, where a read stopped, the line it read last."""
    if not offset:
        return True
    if size < offset:
        return False
    with open(path, "rb") as record:
        record.seek(offset - last_length)
        line = record.read(last_length)
    return hashlib.sha256(line).hexdigest() == last_sha256


def records(path: Path, result: Extraction):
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


def tool_results(record: dict, markers) -> dict[str, bool]:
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


def keep(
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
    from .extraction import Message, UnknownFormat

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


def leave_out(result: Extraction, reason: str) -> None:
    """Count a user-role record that is not returned, under its reason; `counts["other"]` is
    their total."""
    result.left_out[reason] += 1
    result.counts["other"] += 1


def joined_text(parts) -> str:
    """The text of the parts that hold one; a part whose text is not a string holds none."""
    return "".join(
        part["text"]
        for part in parts or []
        if isinstance(part, dict) and isinstance(part.get("text"), str)
    )
