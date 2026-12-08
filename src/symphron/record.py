"""The record's append-only ledgers: the person's words, and the questions and restatements
they were shown.

A ledger line is the canonical JSON of {"prev": <sha256 of the previous line>, "entry": {...}}.
The chain shows that the lines agree with each other, not who wrote them."""

from __future__ import annotations

import fcntl
import functools
import hashlib
import json
import os
import re
import shutil
import subprocess
import tomllib
from collections.abc import Iterable, Iterator
from dataclasses import asdict
from importlib import resources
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


class RedactionUnavailable(Exception):
    """The secret scanner cannot run, so words are not stored."""


def _line(prev: str, entry: dict) -> bytes:
    return (
        json.dumps(
            {"prev": prev, "entry": entry},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        + b"\n"
    )


def _digest(line: bytes) -> str:
    return hashlib.sha256(line).hexdigest()


def _head_path(path: Path) -> Path:
    return path.with_name(path.name + ".head")


def _read_head(path: Path) -> tuple[int, str]:
    """The number of lines and the hash of the last line, as the last append left them."""
    try:
        head = json.loads(_head_path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return 0, GENESIS
    except (UnicodeDecodeError, ValueError):
        raise LedgerFault(path, 0, "has a head that is not JSON") from None
    if not (
        isinstance(head, dict)
        and isinstance(head.get("lines"), int)
        and isinstance(head.get("last"), str)
    ):
        raise LedgerFault(path, 0, "has a head without its line count and last hash")
    return head["lines"], head["last"]


def _write_head(path: Path, lines: int, last: str) -> None:
    head, scratch = _head_path(path), _head_path(path).with_suffix(".head.tmp")
    descriptor = os.open(scratch, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "wb") as out:
        out.write(
            json.dumps({"lines": lines, "last": last}, sort_keys=True).encode("utf-8") + b"\n"
        )
        out.flush()
        os.fsync(out.fileno())
    os.replace(scratch, head)


def _chain(path: Path) -> Iterator[tuple[str, dict]]:
    """Each entry with the hash of its line, checking the chain as it goes and, at the end,
    against the head, which pins the count and the last line so that an edited or removed
    last line shows."""
    prev, number = GENESIS, 0
    try:
        ledger = open(path, "rb")
    except FileNotFoundError:
        ledger = None
    if ledger is not None:
        with ledger:
            for number, line in enumerate(ledger, start=1):
                try:
                    record = json.loads(line.decode("utf-8"))
                    expected = (
                        _line(record["prev"], record["entry"])
                        if isinstance(record, dict)
                        and set(record) == {"prev", "entry"}
                        and isinstance(record["entry"], dict)
                        else None
                    )
                except (UnicodeError, ValueError, TypeError, RecursionError):
                    raise LedgerFault(
                        path, number, "is not a JSON line that can be written back"
                    ) from None
                if expected is None:
                    raise LedgerFault(path, number, "is not a ledger entry")
                if record["prev"] != prev or line != expected:
                    raise LedgerFault(path, number, "does not follow the line before it")
                prev = _digest(line)
                yield prev, record["entry"]
    lines, last = _read_head(path)
    if (lines, last) != (number, prev):
        raise LedgerFault(
            path,
            max(lines, number),
            f"does not match the head ({lines} lines recorded, {number} found, "
            "or the last line differs)",
        )


def verify(path: Path) -> int:
    """The number of lines of an intact ledger; a fault raises LedgerFault."""
    return sum(1 for _ in _chain(path))


def entries(path: Path) -> Iterator[dict]:
    for _, entry in _chain(path):
        yield entry


def append(path: Path, batch: Iterable[dict], *, key=None) -> tuple[int, int]:
    """Append entries under an exclusive lock. With `key`, an entry whose key is stored with
    the same entry adds nothing, and one stored with a different entry stops the whole batch.
    Every line is encoded before anything is written, and written with one call, so a failure
    writes nothing. Returns (added, already present)."""
    batch = list(batch)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        count, stored, prev = 0, {}, GENESIS
        for last, entry in _chain(path):
            count += 1
            prev = last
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
                    raise RewrittenWords(
                        f"{path.name}: {identity!r} is stored with a different entry; "
                        "stored entries are never rewritten"
                    )
                present += 1
                continue
            stored[identity] = entry
            new.append(entry)
        lines = []
        for entry in new:
            line = _line(prev, entry)
            lines.append(line)
            prev = _digest(line)
        data = b"".join(lines)
        while data:
            data = data[os.write(descriptor, data) :]
        os.fsync(descriptor)
        if lines or not _head_path(path).exists():
            _write_head(path, count + len(lines), prev)
    finally:
        os.close(descriptor)  # closing releases the lock, after everything is on disk
    return len(new), present


@functools.cache
def _form_controls() -> tuple[frozenset, frozenset]:
    """The (agent, tool) pairs whose one record answers several questions, and the agents every
    control reply of which answers one question of such a record, from the criteria files."""
    pairs, agents = set(), set()
    for source in (resources.files("symphron") / "criteria").iterdir():
        if source.name.endswith(".toml"):
            criteria = tomllib.loads(source.read_text(encoding="utf-8"))
            pairs.update(
                (criteria["agent"], c["tool"])
                for c in criteria.get("control", [])
                if c.get("shape") == "form"
            )
            if criteria.get("question_reply", {}).get("shape") == "form":
                agents.add(criteria["agent"])
    return frozenset(pairs), frozenset(agents)


def word_key(entry: dict) -> tuple:
    """What identifies a message: its agent, session, record id and time; for an answer of a form,
    which answers several questions in one record, its question as well."""
    pairs, agents = _form_controls()
    question = (
        entry.get("question")
        if (entry["agent"], entry.get("control")) in pairs or entry["agent"] in agents
        else None
    )
    return (
        "words",
        entry["agent"],
        entry["session"],
        entry["message_id"],
        entry["timestamp"],
        question,
    )


def _redaction() -> dict:
    return tomllib.loads(
        (resources.files("symphron") / "conventions.toml").read_text(encoding="utf-8")
    )["redaction"]


def _scanner() -> str | None:
    return shutil.which(_redaction()["scanner"])


def _redact(texts: list[str]) -> list[tuple[str, int]]:
    """Each text with every secret the scanner finds replaced by a mark naming its rule, and
    the number of places replaced. One scanner run per text; a scanner that cannot run raises
    RedactionUnavailable."""
    rules, scanner = _redaction(), _scanner()
    if scanner is None or not os.access(scanner, os.X_OK):
        raise RedactionUnavailable(f"{rules['scanner']} is not on PATH, so words are not stored")
    try:
        version = subprocess.run(
            [scanner, "version"],
            capture_output=True,
            text=True,
            timeout=rules["deadline_seconds"],
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RedactionUnavailable(f"{rules['scanner']} did not run: {error}") from None
    found = tuple(int(n) for n in re.findall(r"\d+", version.stdout)[:3])
    if version.returncode != 0 or found < tuple(
        int(n) for n in rules["minimum_version"].split(".")
    ):
        raise RedactionUnavailable(
            f"{rules['scanner']} {version.stdout.strip()!r} is older than "
            f"{rules['minimum_version']} or failed"
        )
    out = []
    for text in texts:
        try:
            run = subprocess.run(
                [
                    scanner,
                    "stdin",
                    "--no-banner",
                    "--no-color",
                    "--log-level",
                    "error",
                    "--redact=0",
                    "--report-format",
                    "json",
                    "--report-path",
                    "-",
                    "--exit-code",
                    "0",
                ],
                input=text,
                capture_output=True,
                text=True,
                timeout=rules["deadline_seconds"],
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise RedactionUnavailable(f"{rules['scanner']} did not finish: {error}") from None
        if run.returncode != 0:
            raise RedactionUnavailable(
                f"{rules['scanner']} exited {run.returncode}: {run.stderr.strip()[:200]}"
            )
        try:
            findings = json.loads(run.stdout or "[]")
        except ValueError:
            raise RedactionUnavailable(
                f"{rules['scanner']} wrote a report that is not JSON"
            ) from None
        redacted, places = text, 0
        for secret, rule in sorted(
            {(f["Secret"], f["RuleID"]) for f in findings if f.get("Secret")},
            key=lambda pair: -len(pair[0]),
        ):
            count = redacted.count(secret)
            if count:
                redacted = redacted.replace(secret, rules["mark"].format(rule=rule))
                places += count
        out.append((redacted, places))
    return out


def store_words(path: Path, messages: Iterable[Message]) -> tuple[int, int]:
    """Store extracted messages once each, with secrets redacted; a stored message never changes."""
    messages = list(messages)
    for message in messages:
        if hashlib.sha256(message.text.encode("utf-8")).hexdigest() != message.sha256:
            raise ValueError(
                f"message {message.message_id!r} carries a hash that is not the hash of its text"
            )
    batch = []
    for message, (text, places) in zip(messages, _redact([m.text for m in messages]), strict=True):
        fields = {name: value for name, value in asdict(message).items() if value is not None}
        fields |= {
            "text": text,
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "redacted": places,
        }
        batch.append({"kind": "words"} | fields)
    return append(path, batch, key=word_key)
