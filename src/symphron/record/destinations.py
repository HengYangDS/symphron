"""Destinations: where each of the person's own typed messages stands in the record — an item of
the body, or not a request with a reason code — and the acknowledgement rule that writes the
obvious ones at the end of a turn."""

from __future__ import annotations

import json
import os
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from .record import append, conventions, entries
from .view import parse_body


class DestinationFault(Exception):
    """A destination that cannot be recorded: the message, item or reason it names is not there."""


def ledger_path(ledgers: Path) -> Path:
    return ledgers / "destinations.jsonl"


def mark_path(ledgers: Path) -> Path:
    return ledgers / "destinations.json"


def needs_destination(word: dict) -> bool:
    """Only the person's own typed messages need a destination; control answers and relayed or
    pending-origin words do not."""
    return word.get("source") == "own" and "control" not in word


def _identity(entry: object) -> tuple[str, str] | None:
    if not isinstance(entry, dict):
        return None
    mid, digest = entry.get("message_id"), entry.get("sha256")
    return (mid, digest) if isinstance(mid, str) and isinstance(digest, str) else None


def latest(entries_: Iterable[object]) -> dict[tuple[str, str], dict]:
    """The entry in force for each message: the last well-formed entry for its id and text hash.
    An entry that is not a destination is skipped rather than refused."""
    found: dict[tuple[str, str], dict] = {}
    for entry in entries_:
        pair = _identity(entry)
        if pair is not None and isinstance(entry, dict):
            found[pair] = entry
    return found


def _destination(word: dict, have: dict) -> dict | None:
    pair = _identity(word)
    return have.get(pair) if pair is not None else None


def _own_words(ledgers: Path) -> list[tuple[int, dict]]:
    """The person's own typed words, each message once at its first index."""
    seen: set[tuple[str, str]] = set()
    out = []
    for index, word in enumerate(entries(ledgers / "words.jsonl")):
        if not isinstance(word, dict) or not needs_destination(word):
            continue
        pair = _identity(word)
        if pair is None or pair in seen:
            continue
        seen.add(pair)
        out.append((index, word))
    return out


def undestined(ledgers: Path) -> list[tuple[int, dict]]:
    """The person's own typed words with no destination, oldest first, with their index."""
    have = latest(entries(ledger_path(ledgers)))
    return [
        (index, word) for index, word in _own_words(ledgers) if _destination(word, have) is None
    ]


def decided(text: object) -> str | None:
    """The reason code the acknowledgement rule gives `text`, or None."""
    if not isinstance(text, str):
        return None
    rules = conventions()["destinations"]
    folded = "".join(text.split()).casefold()
    if not folded or len(folded) > rules["acknowledgement_max_length"]:
        return None
    return (
        "acknowledgement"
        if folded in {w.casefold() for w in rules["acknowledgement_words"]}
        else None
    )


def mark(ledgers: Path) -> None:
    """Mark the record as having destinations enabled, once: the words held now are older than
    the mark, and messages stored later count as new."""
    path = mark_path(ledgers)
    if path.exists():
        return
    ledgers.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return
    with os.fdopen(descriptor, "w", encoding="utf-8") as out:
        out.write(json.dumps({"after": len(list(entries(ledgers / "words.jsonl")))}) + "\n")


def _after(ledgers: Path, count: int) -> int:
    try:
        kept = json.loads(mark_path(ledgers).read_text(encoding="utf-8"))
    except OSError, ValueError:
        return count
    value = kept.get("after") if isinstance(kept, dict) else None
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else count


def awaiting(ledgers: Path) -> tuple[list[dict], int]:
    """The undestined own typed messages stored after the mark, and the count of those before it."""
    after = _after(ledgers, len(list(entries(ledgers / "words.jsonl"))))
    fresh, older = [], 0
    for index, word in undestined(ledgers):
        if index >= after:
            fresh.append(word)
        else:
            older += 1
    return fresh, older


def _rule_entry(word: dict, reason: str, version: int, now: str) -> dict:
    return {
        "kind": "destination",
        "message_id": word["message_id"],
        "sha256": word["sha256"],
        "to": {"none": reason},
        "by": {"rule": reason, "version": version},
        "at": now,
    }


def applied(ledgers: Path, now: str) -> int:
    """Apply the acknowledgement rule under the ledger lock to every own typed message without a
    destination; return how many entries it appended."""
    rules = conventions()["destinations"]

    def prepare(committed: list) -> list[dict]:
        have = latest(committed)
        batch = []
        for _, word in _own_words(ledgers):
            if _destination(word, have) is not None:
                continue
            reason = decided(word.get("text"))
            if reason is not None:
                batch.append(_rule_entry(word, reason, rules["rule_version"], now))
        return batch

    return append(
        ledger_path(ledgers), prepare=prepare, wait=conventions()["ledger"]["lock_wait_seconds"]
    )[0]


def counts(ledgers: Path) -> dict:
    """Destination counts over the person's own typed messages."""
    have = latest(entries(ledger_path(ledgers)))
    destined = rule = missing = 0
    for _, word in _own_words(ledgers):
        entry = _destination(word, have)
        if entry is None:
            missing += 1
            continue
        destined += 1
        writer = entry.get("by")
        if isinstance(writer, dict) and "rule" in writer:
            rule += 1
    return {"destined": destined, "undestined": missing, "rule": rule}


def set_destination(
    ledgers: Path,
    body_path: Path,
    *,
    message: str,
    item: str | None,
    none: str | None,
    agent: str,
    session: str,
    now: str,
) -> dict:
    """Validate and append one agent-written destination; return the entry."""
    if (item is None) == (none is None):
        raise DestinationFault("a destination needs exactly one of an item and a reason code")
    if none is not None:
        reasons = conventions()["destinations"]["reasons"]
        if none not in reasons:
            raise DestinationFault(
                f"reason {none!r} is not one of the conventions' reasons: {', '.join(reasons)}"
            )
    named = [
        word
        for word in entries(ledgers / "words.jsonl")
        if isinstance(word, dict) and word.get("message_id") == message
    ]
    own = [word for word in named if needs_destination(word)]
    if not named:
        raise DestinationFault(f"no message {message!r} is in the words ledger")
    if not own:
        raise DestinationFault(f"message {message!r} is not one of the person's own typed messages")
    if len({word.get("sha256") for word in own}) > 1:
        raise DestinationFault(f"message {message!r} has more than one text in the words ledger")
    if item is not None:
        ids = {found.id for found in parse_body(body_path.read_text(encoding="utf-8"))}
        if item not in ids:
            raise DestinationFault(f"item {item!r} is not in the body {body_path}")
    entry = {
        "kind": "destination",
        "message_id": message,
        "sha256": own[0]["sha256"],
        "to": {"item": item} if item is not None else {"none": none},
        "by": {"agent": agent, "session": session},
        "at": now,
    }
    mark(ledgers)
    append(ledger_path(ledgers), [entry], wait=conventions()["ledger"]["lock_wait_seconds"])
    return entry


def listing(ledgers: Path, now: str) -> list[dict]:
    """Apply the acknowledgement rule, then return the own typed messages that still have no
    destination, oldest first."""
    mark(ledgers)
    applied(ledgers, now)
    return [word for _, word in undestined(ledgers)]


def _local(stamp: object) -> str:
    if not isinstance(stamp, str):
        return ""
    try:
        return datetime.fromisoformat(stamp).astimezone().isoformat(sep=" ")
    except ValueError:
        return stamp


def _excerpt(text: object, limit: int) -> str:
    if not isinstance(text, str):
        return ""
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[:limit] + " […]"


def section(ledgers: Path, name: str, *, compact: bool) -> list[str]:
    """The projection's lines for the person's own typed messages that still have no destination."""
    fresh, older = awaiting(ledgers)
    total = len(fresh) + older
    if not total:
        return []
    rules = conventions()["destinations"]
    lines = [
        "## No destination yet",
        f"{total} of the person's messages have no destination yet. Set one with: symphron "
        f"destination set --record {name} --message <id> (--item <ITEM> | --none <REASON>) "
        "--agent <agent> --session <session>",
    ]
    if not compact:
        limit = rules["projection_limit"]
        if len(fresh) > limit:
            lines.append(
                f"{len(fresh) - limit} earlier messages are not listed; list them with: "
                f"symphron destination list --record {name}"
            )
        for word in fresh[-limit:]:
            lines.append(
                f"- {word['message_id']} ({word.get('agent')}, {_local(word.get('timestamp'))}): "
                f"{_excerpt(word.get('text'), rules['excerpt_limit'])}"
            )
    if older:
        lines.append(
            f"{older} older messages have no destination; list them with: "
            f"symphron destination list --record {name}"
        )
    return lines
