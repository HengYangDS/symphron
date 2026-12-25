"""The record's append-only ledgers: the person's words, and the questions and restatements they
were shown.

A ledger line is the canonical JSON of {"prev": <sha256 of the previous line>, "entry": {...}}.
The chain shows that the lines agree with each other, not who wrote them."""

from __future__ import annotations

import contextlib
import fcntl
import functools
import hashlib
import json
import os
import time
import tomllib
from collections.abc import Iterable, Iterator
from dataclasses import asdict
from datetime import datetime
from importlib import resources
from pathlib import Path

from symphron import reading

from ..extraction import Message, QuestionLog, conventions
from .redact import redact_texts, redacted_matches
from .rows import QUESTION_ROW, WORDS_ROW, Row, StateFault, checked_rows, text_hash

GENESIS = ""


def real(value: str) -> Path:
    """An absolute path with its symbolic links resolved and its letter case as the disk spells
    it, so that two spellings of one place compare and contain alike."""
    resolved = Path(os.path.realpath(Path(value).expanduser()))
    try:
        handle = os.open(resolved, os.O_RDONLY)
    except OSError:
        return resolved
    try:
        if hasattr(fcntl, "F_GETPATH"):
            spelled = fcntl.fcntl(handle, fcntl.F_GETPATH, bytes(1024)).rstrip(b"\0")
            if spelled:
                return Path(os.fsdecode(spelled))
    except OSError:
        pass
    finally:
        os.close(handle)
    return resolved


def local_stamp(stamp: object) -> str:
    """The time of a message in the host's local time with its offset; no time stays as stored."""
    if not isinstance(stamp, str):
        return ""
    try:
        return datetime.fromisoformat(stamp).astimezone().isoformat(sep=" ")
    except ValueError:
        return stamp


def local_minute(stamp: object) -> str:
    return local_stamp(stamp)[:16]


class LedgerFault(Exception):
    """A ledger line does not fit the chain."""

    def __init__(self, path: Path, line: int, reason: str):
        super().__init__(f"{path}: line {line} {reason}")
        self.line = line


class RewrittenWords(Exception):
    """An entry comes back under a stored key with a different text."""


class LedgerBusy(Exception):
    """Another writer held the ledger's lock longer than this writer may wait."""


class Unfinished(Exception):
    """Storing stopped at its deadline; what was scanned is stored, the rest waits for the next
    store."""

    def __init__(self, stored: int, left: int, rows: int | None = None):
        super().__init__(
            f"stopped at the deadline with {left} messages not yet stored ({stored} stored)"
        )
        self.stored, self.left, self.behind_rows = stored, left, rows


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


def append(
    path: Path,
    batch: Iterable[dict] = (),
    *,
    key=None,
    same=None,
    prepare=None,
    wait: float | None = None,
    seen: tuple[list[tuple[str, dict]], int] | None = None,
    with_entries: bool = False,
    lock_held: bool = False,
):
    """Append entries under an exclusive lock, waited for at most `wait` seconds (LedgerBusy after
    that). With `prepare`, the batch is made under the lock from the committed entries, so what it
    decides from them is still true when it is written. With `key`, an entry whose key is stored
    adds nothing when it equals the stored entry or `same(stored, incoming)` holds, and one whose
    key is stored with a different entry stops the whole batch.
    `seen` is an earlier `committed_entries` read of this ledger (its entries with their line
    hashes, and their length); it is used instead of reading the ledger again when the head still
    pins it and the head file is there, and cannot be given with `prepare`, whose batch is decided
    under the lock from the committed entries. Bytes left after the committed lines by an
    interrupted append are moved to `<ledger>.uncommitted` first. Every line is encoded before
    anything is written, and written with one call, so a failure writes nothing. Returns (added,
    already present), and with `with_entries` also every entry the ledger holds after this call,
    as a tuple."""
    if seen is not None and prepare is not None:
        raise ValueError("append cannot take seen with prepare")
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        if not lock_held:
            _lock(descriptor, path, wait)
        size_now = os.fstat(descriptor).st_size
        if (
            seen is not None
            and (size_now == 0 or _head_path(path).exists())
            and _pinned(path, seen, size_now)
        ):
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
        stored = {}
        if key is not None:
            for _, entry in committed:
                identity = key(entry)
                if identity is not None:
                    stored[identity] = entry
        new, present = [], 0
        for entry in batch:
            if key is None:
                new.append(entry)
                continue
            identity = key(entry)
            if identity is None:
                new.append(entry)
                continue
            if identity in stored:
                if stored[identity] != entry and (
                    same is None or not same(stored[identity], entry)
                ):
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
        held = (*(entry for _, entry in committed), *new) if with_entries else ()
    finally:
        os.close(descriptor)  # closing releases the lock, after everything is on disk
    return (len(new), present, held) if with_entries else (len(new), present)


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


def _form_answer(agent: str | None, control: str | None) -> bool:
    """Whether a reply of this agent and control answers one question of a form, which one record
    answers several of."""
    pairs, agents = form_controls()
    return (agent, control) in pairs or (control is not None and agent in agents)


def word_key(entry: dict) -> tuple | None:
    """What identifies a message: its agent, session, record id and time; for an answer of a form,
    which answers several questions in one record, its question and, when stored, the answer's
    position among the form's answers, which redaction cannot merge. None for another kind of
    entry, which the ledger may hold beside the words."""
    if entry.get("kind") != "words":
        return None
    question = entry.get("question") if _form_answer(entry["agent"], entry.get("control")) else None
    index = (entry["index"],) if question is not None and "index" in entry else ()
    return (
        "words",
        entry["agent"],
        entry["session"],
        entry["message_id"],
        entry["timestamp"],
        question,
        *index,
    )


def _entry_matches(entry: dict, fields: dict, *, kind: str) -> bool:
    """Whether a stored entry is the incoming one (its kind and fields, without its kind):
    identical when it was stored without a redaction, or the same when each redaction mark of the
    stored entry stands for any text of its text and question. Evidence is what the read saw when
    the entry was stored, not part of its identity."""
    entry = {name: value for name, value in entry.items() if name != "evidence"}
    fields = {name: value for name, value in fields.items() if name != "evidence"}
    if entry.get("redacted", 0) == 0:
        stored = {name: value for name, value in entry.items() if name != "redacted"}
        return stored == {"kind": kind} | fields
    kept = ("text", "question", "sha256", "redacted")
    stored = {k: v for k, v in entry.items() if k not in kept}
    incoming = {"kind": kind, **{k: v for k, v in fields.items() if k not in kept}}
    if stored != incoming or ("question" in entry) != ("question" in fields):
        return False
    if "question" in entry and not redacted_matches(entry["question"], fields["question"]):
        return False
    return redacted_matches(entry["text"], fields["text"])


def word_matches(entry: dict, fields: dict) -> bool:
    """Whether a stored words entry is the incoming message, whose kind is `words`."""
    if "index" not in entry:
        # a form answer stored before its position was kept holds its raw question, which tells
        # the answers apart
        fields = {name: value for name, value in fields.items() if name != "index"}
    return _entry_matches(entry, fields, kind="words")


def _alias_matches(entry: dict, fields: dict) -> bool:
    """Whether a stored entry is the incoming message when the stored entry keeps the id and
    time of the message's completed item instead of its own record's: the record id and the time
    are left out of the comparison."""
    return word_matches(
        {k: v for k, v in entry.items() if k not in ("message_id", "timestamp")},
        {k: v for k, v in fields.items() if k not in ("message_id", "timestamp")},
    )


def _same_entry(stored: dict, incoming: dict) -> bool:
    """Whether a stored entry and an incoming one are the same entry, comparing through the
    redaction marks of each side, so two stores of one entry that redacted it differently count
    the second as present."""
    for first, second in ((stored, incoming), (incoming, stored)):
        fields = {k: v for k, v in second.items() if k not in ("kind", "redacted")}
        if _entry_matches(first, fields, kind=first.get("kind")):
            return True
    return False


def _store(
    path: Path,
    entries: list[dict],
    *,
    rules: Row,
    key,
    same,
    present,
    committed: tuple[list[tuple[str, dict]], int],
    deadline: float | None,
    with_entries: bool,
    scan: tuple[str, ...],
):
    """Store entries once each with secrets redacted, for every ledger: refuse a malformed entry
    before scanning, report one already stored present without scanning it again, scan only what
    is new within the deadline, and append what was scanned with its text, hash and redaction
    count. With a deadline (a `time.monotonic()` value), the entries scanned by then are stored
    and Unfinished is raised. Returns (added, present) and, with `with_entries`, every entry the
    ledger holds after the store."""
    if entries:
        checked_rows(entries, rules, StateFault)
    fresh = []
    already_present = 0
    for entry in entries:
        if present(entry):
            already_present += 1
        else:
            fresh.append(entry)
    texts = [entry[name] for entry in fresh for name in scan if name in entry]
    scanned = redact_texts(texts, deadline) if texts else []
    batch, cursor = [], 0
    for entry in fresh:
        names = [name for name in scan if name in entry]
        if cursor + len(names) > len(scanned):
            break
        stored = dict(entry)
        places = 0
        for name in names:
            stored[name], found = scanned[cursor]
            cursor += 1
            places += found
        stored["sha256"] = text_hash(stored["text"])
        stored["redacted"] = places
        batch.append(stored)
    if batch:
        added, already, *held = append(
            path,
            batch,
            key=key,
            same=same,
            seen=committed,
            with_entries=with_entries,
        )
    else:
        added, already, held = 0, 0, [tuple(entry for _, entry in committed[0])]
    if len(batch) < len(fresh):
        raise Unfinished(added, len(fresh) - len(batch))
    if with_entries:
        return added, already_present + already, *held[:1]
    return added, already_present + already


def store_words(
    path: Path,
    messages: Iterable[Message],
    *,
    deadline: float | None = None,
    with_entries: bool = False,
):
    """Store extracted messages once each, with secrets redacted; a stored message never changes.
    A message already stored is reported present and not scanned again: one stored without a
    redaction is compared whole, one stored with a redaction is matched through its marks. A
    control reply's question is scanned with its text. With a deadline (a `time.monotonic()`
    value), the messages scanned by then are stored and Unfinished is raised. Returns (added,
    already present), and with `with_entries` also every entry the words ledger holds after the
    store."""
    messages = list(messages)
    committed, size = committed_entries(path)
    stored: dict[tuple, list[dict]] = {}
    by_record: dict[tuple, list[dict]] = {}
    for _, entry in committed:
        identity = (
            entry.get("agent"),
            entry.get("session"),
            entry.get("message_id"),
            entry.get("timestamp"),
        )
        stored.setdefault(identity, []).append(entry)
        by_record.setdefault(
            (entry.get("agent"), entry.get("session"), entry.get("message_id")), []
        ).append(entry)
    entries, aliases = [], {}
    for message in messages:
        fields = {
            name: value
            for name, value in asdict(message).items()
            if value is not None and name != "completed_id"
        }
        entry = {"kind": "words"} | fields
        entries.append(entry)
        aliases[id(entry)] = getattr(message, "completed_id", None)

    def present(entry: dict) -> bool:
        fields = {name: value for name, value in entry.items() if name != "kind"}
        alias = aliases.get(id(entry))
        identity = (
            fields.get("agent"),
            fields.get("session"),
            fields.get("message_id"),
            fields.get("timestamp"),
        )
        candidates = list(stored.get(identity, []))
        if alias is not None:
            # a stored Codex message may keep the id of its completed item instead of its own
            # record's: the same session, agent and id find it
            for known in by_record.get((fields.get("agent"), fields.get("session"), alias), []):
                if known not in candidates:
                    candidates.append(known)
        matched = any(
            word_matches(known, fields)
            or (
                alias is not None
                and known.get("message_id") == alias
                and _alias_matches(known, fields)
            )
            for known in candidates
        )
        if matched:
            return True
        is_form = _form_answer(fields.get("agent"), fields.get("control"))
        if candidates and not is_form:
            raise RewrittenWords(
                f"{path.name}: {identity!r} is stored with a different entry; "
                "stored entries are never rewritten"
            )
        return False

    return _store(
        path,
        entries,
        rules=WORDS_ROW,
        key=word_key,
        same=_same_entry,
        present=present,
        committed=(committed, size),
        deadline=deadline,
        with_entries=with_entries,
        scan=("text", "question"),
    )


def question_key(entry: dict) -> tuple:
    return (
        "shown",
        entry["agent"],
        entry["session"],
        entry["message_id"],
        entry["timestamp"],
        entry["position"],
        entry["kind"],
    )


def store_questions(
    path: Path,
    log: QuestionLog,
    *,
    deadline: float | None = None,
    with_entries: bool = False,
):
    """Store the logged questions once each, with secrets redacted. With a deadline (a
    `time.monotonic()` value), the questions scanned by then are stored and Unfinished is raised;
    a question is never stored unscanned. Returns (added, already present), and with
    `with_entries` also every entry the question ledger holds after the store."""
    wanted = [shown.entry_for_ledger() for shown in log.questions]
    committed, size = committed_entries(path)
    stored = {question_key(e): e for _, e in committed} if wanted else {}

    def present(entry: dict) -> bool:
        known = stored.get(question_key(entry))
        return known is not None and _same_entry(known, entry)

    return _store(
        path,
        wanted,
        rules=QUESTION_ROW,
        key=question_key,
        same=_same_entry,
        present=present,
        committed=(committed, size),
        deadline=deadline,
        with_entries=with_entries,
        scan=("text",),
    )
