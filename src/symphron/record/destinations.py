"""Destinations: where each of the person's own typed messages stands in the record — an item of
the body, or not a request with a reason code — and the acknowledgement rule that writes the
obvious ones at the end of a turn."""

from __future__ import annotations

import errno
import json
import os
import tempfile
import unicodedata
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from symphron import reading

from .items import ItemFault, load, require_ledger
from .record import LedgerFault, append, conventions, entries
from .rows import StateFault, moment

if TYPE_CHECKING:
    from .ledgers import Ledgers


class DestinationFault(Exception):
    """A destination that cannot be recorded: the message, item or reason it names is not there."""

    def __init__(self, message="", *, impact=None):
        super().__init__(message)
        self.impact = impact


def needs_destination(word: dict) -> bool:
    """Only the person's own typed messages need a destination; control answers and relayed or
    pending-origin words do not."""
    return word.get("source") == "own" and "control" not in word


def _identity(entry: dict) -> tuple[str, str] | None:
    mid, digest = entry.get("message_id"), entry.get("sha256")
    return (mid, digest) if isinstance(mid, str) and isinstance(digest, str) else None


def _to_valid(to: object) -> bool:
    """Whether a destination's `to` names one item or one of the conventions' reason codes."""
    if not isinstance(to, dict) or len(to) != 1:
        return False
    if "item" in to:
        return isinstance(to["item"], str) and bool(to["item"])
    return "none" in to and to["none"] in conventions()["destinations"]["reasons"]


def latest(entries_: Iterable[object]) -> dict[tuple[str, str], dict]:
    """The entry in force for each message: the last well-formed entry for its id and text hash.
    An entry that is not a destination, or names no valid destination, is skipped rather than
    refused."""
    found: dict[tuple[str, str], dict] = {}
    for entry in entries_:
        if not isinstance(entry, dict):
            continue
        pair = _identity(entry)
        if pair is not None and entry.get("kind") == "destination" and _to_valid(entry.get("to")):
            found[pair] = entry
    return found


def _destination(word: dict, have: dict) -> dict | None:
    pair = _identity(word)
    return have.get(pair) if pair is not None else None


def _own_words(
    ledgers: Ledgers,
    *,
    words: Iterable[dict] | None = None,
    live=None,
    indexed: Sequence[tuple[int, dict]] | None = None,
) -> list[tuple[int, dict]]:
    """The person's own typed words, each message once at its first index."""
    seen: set[tuple[str, str]] = set()
    out = []
    if indexed is None:
        live = live if live is not None else ledgers.live()
        try:
            indexed = live.indexed("words", words)
        except StateFault as error:
            raise DestinationFault(f"the words ledger cannot be read ({error})") from None
    for index, word in indexed:
        if word.get("kind") not in (None, "words") or not needs_destination(word):
            continue
        pair = _identity(word)
        if pair is None:
            raise DestinationFault(
                f"a typed message of the person has no message_id and sha256: {word!r}"
            )
        if pair in seen:
            continue
        seen.add(pair)
        out.append((index, word))
    return out


def undestined(
    ledgers: Ledgers,
    *,
    words: Iterable[dict] | None = None,
    indexed: Sequence[tuple[int, dict]] | None = None,
) -> list[tuple[int, dict]]:
    """The person's own typed words with no destination, oldest first by their time, with their
    ledger index. `indexed` are the live words rows with their ledger indexes, already read."""
    have = latest(entries(ledgers.destinations))
    found = [
        (index, word)
        for index, word in _own_words(ledgers, words=words, indexed=indexed)
        if _destination(word, have) is None
    ]
    return sorted(
        found,
        key=lambda pair: (
            moment(pair[1].get("timestamp"), "a word", StateFault),
            pair[0],
        ),
    )


def decided(text: object) -> str | None:
    """The reason code the acknowledgement rule gives `text`, or None. Whitespace and
    punctuation are dropped before the comparison, so 「继续推进。」 is the listed 「继续推进」."""
    if not isinstance(text, str):
        return None
    rules = conventions()["destinations"]
    folded = "".join(
        ch for ch in text if not ch.isspace() and not unicodedata.category(ch).startswith("P")
    ).casefold()
    if not folded or len(folded) > rules["acknowledgement_max_length"]:
        return None
    return (
        "acknowledgement"
        if folded in {w.casefold() for w in rules["acknowledgement_words"]}
        else None
    )


class Mark:
    """The destinations mark beside a ledger: the count of words older than it. It is written once
    and moved into place whole, so a reader sees it complete or not at all. An absent or empty mark
    counts every word as older; one that exists with text it cannot read is a fault naming it."""

    def __init__(self, ledgers: Ledgers):
        self.path = ledgers.destination_mark

    def read(self) -> int | None:
        """The count the mark holds, or None when there is no mark or it is empty, which an
        interrupted write leaves."""
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        except (OSError, UnicodeDecodeError) as error:
            raise DestinationFault(
                f"the destination mark {self.path} cannot be read ({error})"
            ) from None
        if not text:
            return None
        try:
            kept = reading.loads(text)
        except ValueError as error:
            raise DestinationFault(
                f"the destination mark {self.path} cannot be read ({error})"
            ) from None
        value = kept.get("after") if isinstance(kept, dict) else None
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return value
        raise DestinationFault(
            f"the destination mark {self.path} cannot be read (no `after` count)"
        )

    def _empty(self, path: Path) -> bool:
        try:
            return path.stat().st_size == 0
        except FileNotFoundError:
            return False

    def write(self, count: int) -> None:
        """Write the mark with `count` once; an existing mark is left as it is, and an empty mark
        an interrupted write left is replaced whole."""
        path = self.path
        path.parent.mkdir(parents=True, exist_ok=True)
        content = (json.dumps({"after": count}) + "\n").encode("utf-8")
        descriptor, scratch = tempfile.mkstemp(
            prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
        )
        scratch_path = Path(scratch)
        try:
            with os.fdopen(descriptor, "wb") as out:
                out.write(content)
                out.flush()
                os.fsync(out.fileno())
            os.chmod(scratch_path, 0o600)
            try:
                os.link(scratch_path, path)
            except FileExistsError:
                if not self._empty(path):
                    return
                path.unlink(missing_ok=True)
                try:
                    os.link(scratch_path, path)
                except FileExistsError:
                    return
            except OSError as error:
                if error.errno not in (errno.EPERM, errno.EXDEV, errno.ENOTSUP, errno.EOPNOTSUPP):
                    raise
                # no hard links here: create the mark exclusively and write it; a complete mark
                # another writer made stays, and an empty mark an interrupted write left is
                # replaced
                try:
                    exclusive = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                except FileExistsError:
                    if not self._empty(path):
                        return
                    path.unlink(missing_ok=True)
                    try:
                        exclusive = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                    except FileExistsError:
                        return
                with os.fdopen(exclusive, "wb") as out:
                    out.write(content)
                    out.flush()
                    os.fsync(out.fileno())
        finally:
            scratch_path.unlink(missing_ok=True)


def mark(ledgers: Ledgers) -> None:
    """Mark the record as having destinations enabled, once: the words held now are older than
    the mark, and messages stored later count as new."""
    if Mark(ledgers).read() is not None:
        return
    Mark(ledgers).write(len(list(entries(ledgers.words))))


def awaiting(
    ledgers: Ledgers, *, indexed: Sequence[tuple[int, dict]] | None = None
) -> tuple[list[dict], int]:
    """The undestined own typed messages stored after the mark, and the count of those before it.
    `indexed` are the live words rows with their ledger indexes, already read; without it they
    are read here."""
    words = undestined(ledgers, indexed=indexed)
    after = Mark(ledgers).read()
    fresh, older = [], 0
    for index, word in words:
        if after is not None and index >= after:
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


def applied(ledgers: Ledgers, now: str, *, words: Iterable[dict] | None = None) -> int:
    """Apply the acknowledgement rule under the ledger lock to every own typed message without a
    destination; return how many entries it appended."""
    rules = conventions()["destinations"]

    def prepare(committed: list) -> list[dict]:
        rows = list(entries(ledgers.words)) if words is None else list(words)
        have = latest(committed)
        batch = []
        for _, word in _own_words(ledgers, words=rows):
            if _destination(word, have) is not None:
                continue
            reason = decided(word.get("text"))
            if reason is not None:
                batch.append(_rule_entry(word, reason, rules["rule_version"], now))
        return batch

    return append(
        ledgers.destinations, prepare=prepare, wait=conventions()["ledger"]["lock_wait_seconds"]
    )[0]


def counts(ledgers: Ledgers) -> dict:
    """Destination counts over the person's own typed messages."""
    have = latest(entries(ledgers.destinations))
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
    ledgers: Ledgers,
    *,
    message: str,
    item: str | None,
    none: str | None,
    agent: str,
    session: str,
    now: str,
) -> dict:
    """Validate and append one agent-written destination; return the entry."""
    if not (isinstance(agent, str) and isinstance(session, str)):
        raise DestinationFault("a destination needs an agent and a session")
    from .item_write.validate import writer as checked_writer

    try:
        checked_writer(agent, session)
    except ItemFault as error:
        raise DestinationFault(str(error)) from None
    if (item is None) == (none is None):
        raise DestinationFault("a destination needs exactly one of an item and a reason code")
    if none is not None:
        reasons = conventions()["destinations"]["reasons"]
        if none not in reasons:
            raise DestinationFault(
                f"reason {none!r} is not one of the conventions' reasons: {', '.join(reasons)}"
            )
    try:
        live_rows = ledgers.live().rows("words")
    except StateFault as error:
        raise DestinationFault(f"the words ledger cannot be read ({error})") from None
    named = [word for word in live_rows if word.get("message_id") == message]
    own = [
        word for word in named if word.get("kind") in (None, "words") and needs_destination(word)
    ]
    if not named:
        raise DestinationFault(f"no message {message!r} is in the words ledger")
    if not own:
        raise DestinationFault(f"message {message!r} is not one of the person's own typed messages")
    if not all(isinstance(word.get("sha256"), str) and word["sha256"] for word in own):
        raise DestinationFault(f"message {message!r} has no text hash in the words ledger")
    if len({word["sha256"] for word in own}) > 1:
        raise DestinationFault(f"message {message!r} has more than one text in the words ledger")
    if item is not None:
        try:
            require_ledger(ledgers)
            stored = load(ledgers)
        except ItemFault as error:
            raise DestinationFault(str(error)) from None
        except (LedgerFault, OSError) as error:
            raise DestinationFault(f"the items ledger cannot be read ({error})") from None
        if item not in stored:
            raise DestinationFault(f"item {item!r} is not in the items ledger")
    entry = {
        "kind": "destination",
        "message_id": message,
        "sha256": own[0]["sha256"],
        "to": {"item": item} if item is not None else {"none": none},
        "by": {"agent": agent, "session": session},
        "at": now,
    }
    append(ledgers.destinations, [entry], wait=conventions()["ledger"]["lock_wait_seconds"])
    try:
        mark(ledgers)
    except (DestinationFault, OSError) as error:
        raise DestinationFault(
            f"the destination was recorded, but the destination mark could not be written "
            f"({error})",
            impact="the destination was recorded, but the destination mark could not be written",
        ) from None
    return entry


def listing(ledgers: Ledgers, now: str) -> list[dict]:
    """Apply the acknowledgement rule, then return the own typed messages that still have no
    destination, oldest first."""
    mark(ledgers)
    applied(ledgers, now)
    return [word for _, word in undestined(ledgers)]
