"""The record's append-only ledgers: the person's words, and the questions and restatements they were shown.

A ledger line is the canonical JSON of {"prev": <sha256 of the previous line>, "entry": {...}}. The chain
shows that the lines agree with each other, not who wrote them."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
from collections.abc import Iterable, Iterator
from dataclasses import asdict
from pathlib import Path

from symphron.extract import Message

GENESIS = ""


class LedgerFault(Exception):
    """A ledger line does not fit the chain."""

    def __init__(self, path: Path, line: int, reason: str):
        super().__init__(f"{path}: line {line} {reason}")
        self.line = line


class RewrittenWords(Exception):
    """An entry comes back under a stored key with a different text."""


def _line(prev: str, entry: dict) -> bytes:
    return json.dumps({"prev": prev, "entry": entry}, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n"


def _digest(line: bytes) -> str:
    return hashlib.sha256(line).hexdigest()


def _chain(path: Path) -> Iterator[tuple[str, dict]]:
    """Each entry with the hash of its line, checking the chain as it goes."""
    prev = GENESIS
    try:
        ledger = open(path, "rb")
    except FileNotFoundError:
        return
    with ledger:
        for number, line in enumerate(ledger, start=1):
            try:
                record = json.loads(line.decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                raise LedgerFault(path, number, "is not a JSON line") from None
            if not (isinstance(record, dict) and set(record) == {"prev", "entry"} and isinstance(record["entry"], dict)):
                raise LedgerFault(path, number, "is not a ledger entry")
            if record["prev"] != prev or line != _line(record["prev"], record["entry"]):
                raise LedgerFault(path, number, "does not follow the line before it")
            prev = _digest(line)
            yield prev, record["entry"]


def verify(path: Path) -> int:
    """The number of lines of an intact ledger; a fault raises LedgerFault."""
    return sum(1 for _ in _chain(path))


def entries(path: Path) -> Iterator[dict]:
    for _, entry in _chain(path):
        yield entry


def append(path: Path, batch: Iterable[dict], *, key=None) -> tuple[int, int]:
    """Append entries under an exclusive lock. With `key`, an entry whose key is stored with the same
    entry adds nothing, and one stored with a different entry stops the whole batch before any write.
    Returns (added, already present)."""
    batch = list(batch)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(descriptor, "r+b") as ledger:
        fcntl.flock(ledger, fcntl.LOCK_EX)
        try:
            prev, stored = GENESIS, {}
            for prev, entry in _chain(path):
                if key is not None:
                    stored[key(entry)] = entry
            new, present = [], 0
            for entry in batch:
                if key is None:
                    new.append(entry)
                    continue
                identity = key(entry)
                if identity in stored:
                    if stored[identity] != entry:
                        raise RewrittenWords(f"{path.name}: {identity!r} is stored with a different entry; stored entries are never rewritten")
                    present += 1
                    continue
                stored[identity] = entry
                new.append(entry)
            for entry in new:
                line = _line(prev, entry)
                ledger.write(line)
                prev = _digest(line)
            ledger.flush()
            os.fsync(ledger.fileno())
        finally:
            fcntl.flock(ledger, fcntl.LOCK_UN)
    return len(new), present


def word_key(entry: dict) -> tuple:
    """What identifies a message: the identity the extraction refuses to return twice, with its agent."""
    return ("words", entry["agent"], entry["session"], entry["message_id"], entry["timestamp"], entry.get("question"))


def store_words(path: Path, messages: Iterable[Message]) -> tuple[int, int]:
    """Store extracted messages once each; a stored message never changes."""
    batch = []
    for message in messages:
        if hashlib.sha256(message.text.encode("utf-8")).hexdigest() != message.sha256:
            raise ValueError(f"message {message.message_id!r} carries a hash that is not the hash of its text")
        batch.append({"kind": "words"} | {name: value for name, value in asdict(message).items() if value is not None})
    return append(path, batch, key=word_key)
