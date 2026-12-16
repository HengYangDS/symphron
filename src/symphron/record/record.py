"""The record's append-only ledgers: the person's words, and the questions and restatements they
were shown.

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
import time
import tomllib
from collections.abc import Iterable, Iterator
from dataclasses import asdict
from importlib import resources
from pathlib import Path

from symphron import reading

from ..extraction import Message, conventions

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


class LedgerBusy(Exception):
    """Another writer held the ledger's lock longer than this writer may wait."""


class Unfinished(Exception):
    """Storing stopped at its deadline; what was scanned is stored, the rest waits for the next
    store."""

    def __init__(self, stored: int, left: int):
        super().__init__(
            f"stopped at the deadline with {left} messages not yet stored ({stored} stored)"
        )
        self.stored, self.left = stored, left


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
        head = reading.loads(_head_path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return 0, GENESIS
    except UnicodeDecodeError, ValueError:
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


def _checked(path: Path, number: int, line: bytes, prev: str) -> tuple[str, dict]:
    """The hash of a line and its entry, if it is a ledger line that follows the line hashed
    `prev`."""
    try:
        record = reading.loads(line.decode("utf-8"))
        expected = (
            _line(record["prev"], record["entry"])
            if isinstance(record, dict)
            and set(record) == {"prev", "entry"}
            and isinstance(record["entry"], dict)
            else None
        )
    except UnicodeError, ValueError, TypeError, RecursionError:
        raise LedgerFault(path, number, "is not a JSON line that can be written back") from None
    if expected is None:
        raise LedgerFault(path, number, "is not a ledger entry")
    if record["prev"] != prev or line != expected:
        raise LedgerFault(path, number, "does not follow the line before it")
    return _digest(line), record["entry"]


def _chain(path: Path) -> Iterator[tuple[str, dict]]:
    """Each entry of the whole file with the hash of its line, checking the chain as it goes and,
    at the end, against the head, which pins the count and the last line so that an edited or
    removed last line shows. Lines after the head (an append interrupted before its head was
    written) are a fault here."""
    prev, number = GENESIS, 0
    try:
        ledger = open(path, "rb")
    except FileNotFoundError:
        ledger = None
    if ledger is not None:
        with ledger:
            for number, line in enumerate(ledger, start=1):
                prev, entry = _checked(path, number, line, prev)
                yield prev, entry
    lines, last = _read_head(path)
    if (lines, last) != (number, prev):
        raise LedgerFault(
            path,
            max(lines, number),
            f"does not match the head ({lines} lines recorded, {number} found, "
            "or the last line differs)",
        )


def committed_entries(path: Path) -> tuple[list[tuple[str, dict]], int]:
    """The entries the head commits, each with the hash of its line, and their length in bytes.
    The head is written after the lines it commits, so a reader that reads it first sees a whole
    append or none of it; bytes after the committed lines are an interrupted append and are not
    read. A ledger with lines but no head, fewer lines than its head records, or a last committed
    line that differs, is a fault."""
    head_exists = _head_path(path).exists()
    lines, last = _read_head(path)
    try:
        ledger = open(path, "rb")
    except FileNotFoundError:
        if lines:
            raise LedgerFault(path, lines, "is missing, but its head records lines") from None
        return [], 0
    out, prev, size = [], GENESIS, 0
    with ledger:
        if not head_exists and ledger.read(1):
            raise LedgerFault(path, 1, "has lines but no head")
        ledger.seek(0)
        for number in range(1, lines + 1):
            line = ledger.readline()
            if not line.endswith(b"\n"):
                raise LedgerFault(path, number, f"is missing; the head records {lines} lines")
            prev, entry = _checked(path, number, line, prev)
            out.append((prev, entry))
            size += len(line)
    if prev != last:
        raise LedgerFault(path, lines, "does not match the head (the last line differs)")
    return out, size


def _pinned(path: Path, seen: tuple[list[tuple[str, dict]], int], size: int) -> bool:
    """Whether the ledger `seen` by an earlier `committed_entries` read still holds exactly the
    lines its head pins, in a file of at least the `size` bytes that read covered."""
    committed, covered = seen
    lines, last = _read_head(path)
    own = committed[-1][0] if committed else GENESIS
    return (lines, last) == (len(committed), own) and size >= covered


def verify(path: Path) -> int:
    """The number of lines of an intact ledger; a fault, including lines after the head, raises
    LedgerFault."""
    return sum(1 for _ in _chain(path))


def entries(path: Path) -> Iterator[dict]:
    """The committed entries; lines of an append interrupted before its head are not among them."""
    for _, entry in committed_entries(path)[0]:
        yield entry


def _lock(descriptor: int, path: Path, wait: float | None) -> None:
    wait = conventions()["ledger"]["lock_wait_seconds"] if wait is None else wait
    deadline = time.monotonic() + wait
    while True:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except BlockingIOError:
            if time.monotonic() >= deadline:
                raise LedgerBusy(
                    f"{path.name}: another writer held the lock for more than {wait} s"
                ) from None
            time.sleep(0.05)


def append(
    path: Path,
    batch: Iterable[dict] = (),
    *,
    key=None,
    prepare=None,
    wait: float | None = None,
    seen: tuple[list[tuple[str, dict]], int] | None = None,
    keep: list[dict] | None = None,
) -> tuple[int, int]:
    """Append entries under an exclusive lock, waited for at most `wait` seconds (LedgerBusy
    after that). With `prepare`, the batch is made under the lock from the committed entries, so
    what it decides from them is still true when it is written. With `key`, an entry whose key is
    stored with the same entry adds nothing, and one stored with a different entry stops the
    whole batch. `seen` is an earlier `committed_entries` read of this ledger (its entries with
    their line hashes, and their length); it is used instead of reading the ledger again when the
    head still pins it, and cannot be given with `prepare`, whose batch is decided under the lock
    from
    the committed entries. Bytes left after the committed lines by an interrupted append are moved
    to `<ledger>.uncommitted` first. Every line is encoded before anything is written, and written
    with one call, so a failure writes nothing. With `keep`, the list is cleared and filled with
    every entry the ledger holds after this call, the committed entries and the new ones. Returns
    (added, already present)."""
    if seen is not None and prepare is not None:
        raise ValueError("append cannot take seen with prepare")
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        _lock(descriptor, path, wait)
        if seen is not None and _pinned(path, seen, os.fstat(descriptor).st_size):
            committed, size = seen
        else:
            committed, size = committed_entries(path)
        if os.fstat(descriptor).st_size > size:
            with open(path, "rb") as ledger:
                ledger.seek(size)
                tail = ledger.read()
            aside = os.open(
                path.with_name(path.name + ".uncommitted"),
                os.O_WRONLY | os.O_CREAT | os.O_APPEND,
                0o600,
            )
            try:
                while tail:
                    tail = tail[os.write(aside, tail) :]
                os.fsync(aside)
            finally:
                os.close(aside)
            os.ftruncate(descriptor, size)
        if not _head_path(path).exists():
            # the head comes before the first line, so a crash inside the first append leaves a
            # whole append (none) and the lines after it are moved aside by the next writer
            _write_head(path, 0, GENESIS)
        prev, count = (committed[-1][0] if committed else GENESIS), len(committed)
        batch = list(prepare([entry for _, entry in committed]) if prepare is not None else batch)
        stored = {key(entry): entry for _, entry in committed} if key is not None else {}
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
        if keep is not None:
            keep.clear()
            keep.extend(entry for _, entry in committed)
            keep.extend(new)
    finally:
        os.close(descriptor)  # closing releases the lock, after everything is on disk
    return len(new), present


@functools.cache
def form_controls() -> tuple[frozenset, frozenset]:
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
    pairs, agents = form_controls()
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
    return conventions()["redaction"]


def _scanner() -> str | None:
    return shutil.which(_redaction()["scanner"])


def redact_texts(texts: list[str], deadline: float | None = None) -> list[tuple[str, int]]:
    """Each text with every secret the scanner finds replaced by a mark naming its rule, and the
    number of places replaced. The texts go to the scanner in batches of the declared size, so the
    scanner runs once per batch and each text is replaced with the secrets its batch reports; a
    scanner that cannot run raises RedactionUnavailable. With a deadline (a `time.monotonic()`
    value), scanning stops there, at a batch boundary, and the texts scanned so far are returned, so
    the result may be shorter than `texts`; a run cut short by the deadline is the deadline reached,
    while a run that outlasts the scanner's own limit is a scanner that did not finish."""
    rules, scanner = _redaction(), _scanner()
    if scanner is None or not os.access(scanner, os.X_OK):
        raise RedactionUnavailable(f"{rules['scanner']} is not on PATH, so words are not stored")

    def left() -> float:
        return float("inf") if deadline is None else deadline - time.monotonic()

    def limit() -> tuple[float, bool]:
        """A run's timeout, and whether it is the deadline rather than the scanner's limit."""
        remaining = left()
        return min(rules["deadline_seconds"], remaining), remaining < rules["deadline_seconds"]

    if left() <= 0:
        return []
    timeout, by_deadline = limit()
    try:
        version = subprocess.run(
            [scanner, "version"],
            capture_output=True,
            text=True,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired as error:
        if by_deadline:
            return []
        raise RedactionUnavailable(f"{rules['scanner']} did not run: {error}") from None
    except OSError as error:
        raise RedactionUnavailable(f"{rules['scanner']} did not run: {error}") from None
    found = tuple(int(n) for n in re.findall(r"\d+", version.stdout)[:3])
    if version.returncode != 0 or found < tuple(
        int(n) for n in rules["minimum_version"].split(".")
    ):
        raise RedactionUnavailable(
            f"{rules['scanner']} {version.stdout.strip()!r} is older than "
            f"{rules['minimum_version']} or failed"
        )
    size, out = int(rules["batch_texts"]), []
    for start in range(0, len(texts), size):
        if left() <= 0:
            break
        batch = texts[start : start + size]
        timeout, by_deadline = limit()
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
                input="\n".join(batch),
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired as error:
            if by_deadline:
                break
            raise RedactionUnavailable(f"{rules['scanner']} did not finish: {error}") from None
        except OSError as error:
            raise RedactionUnavailable(f"{rules['scanner']} did not finish: {error}") from None
        if run.returncode != 0:
            raise RedactionUnavailable(
                f"{rules['scanner']} exited {run.returncode}: {run.stderr.strip()[:200]}"
            )
        try:
            findings = reading.loads(run.stdout or "[]")
        except ValueError:
            raise RedactionUnavailable(
                f"{rules['scanner']} wrote a report that is not JSON"
            ) from None
        # a secret written across two texts of a batch is in no text of the batch, so replacing it
        # in each text changes nothing there
        secrets = sorted(
            {(f["Secret"], f["RuleID"]) for f in findings if f.get("Secret")},
            key=lambda pair: -len(pair[0]),
        )
        for text in batch:
            redacted, places = text, 0
            for secret, rule in secrets:
                count = redacted.count(secret)
                if count:
                    redacted = redacted.replace(secret, rules["mark"].format(rule=rule))
                    places += count
            out.append((redacted, places))
    return out


def store_words(
    path: Path,
    messages: Iterable[Message],
    *,
    deadline: float | None = None,
    keep: list[dict] | None = None,
) -> tuple[int, int]:
    """Store extracted messages once each, with secrets redacted; a stored message never changes.
    A message already stored without redaction is compared by its hash and not scanned again; one
    stored with a redaction is scanned again, so that no hash of a text holding a secret is ever
    kept. With a deadline (a `time.monotonic()` value), the messages scanned by then are stored
    and Unfinished is raised. With `keep`, the list is filled with the entries the words ledger
    holds after the store."""
    messages = list(messages)
    for message in messages:
        if hashlib.sha256(message.text.encode("utf-8")).hexdigest() != message.sha256:
            raise ValueError(
                f"message {message.message_id!r} carries a hash that is not the hash of its text"
            )
    committed, size = committed_entries(path)
    stored = {word_key(entry): entry for _, entry in committed}
    fresh, rescan, present = [], [], 0
    for message in messages:
        fields = {name: value for name, value in asdict(message).items() if value is not None}
        known = stored.get(word_key(fields))
        if known is not None and known.get("redacted") == 0:
            if known != {"kind": "words"} | fields | {"redacted": 0}:
                raise RewrittenWords(
                    f"{path.name}: {word_key(fields)!r} is stored with a different entry; "
                    "stored entries are never rewritten"
                )
            present += 1
            continue
        (rescan if known is not None else fresh).append((message, fields))
    # what is new goes first: a deadline that stops the scan still stores this turn's words
    to_scan = fresh + rescan
    scanned = redact_texts([m.text for m, _ in to_scan], deadline) if to_scan else []
    batch = []
    # scanned stops at the deadline, so it may be shorter than to_scan
    for (_message, fields), (text, places) in zip(to_scan, scanned, strict=False):
        fields |= {
            "text": text,
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "redacted": places,
        }
        batch.append({"kind": "words"} | fields)
    if batch:
        added, already = append(path, batch, key=word_key, seen=(committed, size), keep=keep)
    else:
        added, already = 0, 0
        if keep is not None:
            keep.clear()
            keep.extend(entry for _, entry in committed)
    if len(scanned) < len(to_scan):
        raise Unfinished(added, len(to_scan) - len(scanned))
    return added, present + already
