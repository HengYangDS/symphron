"""The ledger file format: the canonical JSON line, the head file, the hash chain and its
checks, and the advisory write lock. A record file is an append-only ledger in which each line
names the hash of the line before it; the chain shows that the lines agree with each other, not
who wrote them."""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import time
from collections.abc import Iterator
from pathlib import Path

from symphron import reading

from ..extraction import conventions

GENESIS = ""


class LedgerFault(Exception):
    """A ledger line does not fit the chain."""

    def __init__(self, path: Path, line: int, reason: str):
        super().__init__(f"{path}: line {line} {reason}")
        self.line = line


class LedgerBusy(Exception):
    """Another writer held the ledger's lock longer than this writer may wait."""


def _line(prev: str, entry: dict) -> bytes:
    packed = json.dumps(
        {"prev": prev, "entry": entry}, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return packed.encode("utf-8") + b"\n"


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
        and type(head.get("lines")) is int
        and head["lines"] >= 0
        and isinstance(head.get("last"), str)
    ):
        raise LedgerFault(path, 0, "has a head without its line count and last hash")
    return head["lines"], head["last"]


def _write_head(path: Path, lines: int, last: str) -> None:
    head = json.dumps({"lines": lines, "last": last}, sort_keys=True).encode("utf-8") + b"\n"
    reading.replace_file(_head_path(path), head)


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


def _committed(path: Path, *, strict: bool) -> tuple[list[tuple[str, dict]], int]:
    """The entries the head commits, each with the hash of its line, and their length in bytes.
    The head is written after the lines it commits, so a reader that reads it first sees a whole
    append or none of it; bytes after the committed lines are an interrupted append and are not
    read, unless `strict`, which checks them as lines and requires the head to pin the whole
    file. Lines with no head are read once more when the head appears meanwhile, the window of
    another process's first append, and otherwise raise LedgerFault."""
    for attempt in range(2):
        head_exists = _head_path(path).exists()
        lines, last = _read_head(path)
        try:
            ledger = open(path, "rb")
        except FileNotFoundError:
            if lines:
                raise LedgerFault(path, lines, "is missing, but its head records lines") from None
            if strict and last != GENESIS:
                raise LedgerFault(
                    path,
                    0,
                    "does not match the head (0 lines recorded, or the last line differs)",
                ) from None
            return [], 0
        out, prev, size = [], GENESIS, 0
        with ledger:
            if not head_exists and ledger.read(1):
                if attempt == 0 and _head_path(path).exists():
                    continue
                raise LedgerFault(path, 1, "has lines but no head")
            ledger.seek(0)
            number = 0
            for number in range(1, lines + 1):
                line = ledger.readline()
                if not line.endswith(b"\n"):
                    raise LedgerFault(path, number, f"is missing; the head records {lines} lines")
                prev, entry = _checked(path, number, line, prev)
                out.append((prev, entry))
                size += len(line)
            if strict:
                for number, line in enumerate(ledger, start=lines + 1):
                    prev, _ = _checked(path, number, line, prev)
                if number != lines or prev != last:
                    raise LedgerFault(
                        path,
                        max(lines, number),
                        f"does not match the head ({lines} lines recorded, {number} found, "
                        "or the last line differs)",
                    )
            elif prev != last:
                raise LedgerFault(path, lines, "does not match the head (the last line differs)")
        return out, size
    raise AssertionError("unreachable: the second attempt returns or raises")


def committed_entries(path: Path) -> tuple[list[tuple[str, dict]], int]:
    """The entries the head commits, each with the hash of its line, and their length in bytes.
    Bytes after the committed lines are an interrupted append and are not read. A ledger with
    lines but no head, fewer lines than its head records, or a last committed line that differs,
    is a fault."""
    return _committed(path, strict=False)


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
    return len(_committed(path, strict=True)[0])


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
                    f"{Path(path).name}: another writer held the lock for more than {wait} s"
                ) from None
            time.sleep(0.05)


@contextlib.contextmanager
def ledger_lock(path: Path, wait: float | None = None):
    """Hold a ledger folder's exclusive write lock around a whole change, such as reading the
    items, checking the body, appending and rewriting the body. `append(..., lock_held=True)`
    writes inside such a hold without taking the ledger's own lock again."""
    descriptor = os.open(path, os.O_RDONLY)
    try:
        _lock(descriptor, path, wait)
        yield
    finally:
        os.close(descriptor)
