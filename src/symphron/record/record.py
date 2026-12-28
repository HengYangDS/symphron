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
from collections.abc import Callable, Iterable, Iterator
from dataclasses import asdict, dataclass
from importlib import resources
from pathlib import Path

from symphron import reading

from ..extraction import Message, QuestionLog, conventions
from .redact import redact_texts, redacted_matches
from .rows import QUESTION_ROW, WORDS_ROW, Row, StateFault, checked_rows, text_hash

GENESIS = ""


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


def append(
    path: Path,
    batch: Iterable[dict] = (),
    *,
    kind: EntryKind | None = None,
    key=None,
    same=None,
    prepare=None,
    wait: float | None = None,
    seen: tuple[list[tuple[str, dict]], int] | None = None,
    with_entries: bool = False,
    lock_held: bool = False,
    aliases: Iterable[str | None] | None = None,
):
    """Append entries under an exclusive lock, waited for at most `wait` seconds (LedgerBusy after
    that). With `prepare`, the batch is made under the lock from the committed entries, so what it
    decides from them is still true when it is written. With `kind`, an entry the ledger already
    holds as the same entry adds nothing, and one whose identity is stored with a different entry
    stops the whole batch; `aliases`, aligned with the batch, names each entry's completed item
    when a stored entry may keep that item's id and time. `key` and `same` build a kind whose
    entries are the same when `same(stored, incoming)` holds, or only when identical.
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
    if kind is not None and (key is not None or same is not None):
        raise ValueError("append cannot take kind with key or same")
    if kind is None and same is not None and key is None:
        raise ValueError("append cannot take same without key")
    if kind is None and key is not None:
        kind = EntryKind(key, same=same or (lambda stored, incoming: stored == incoming))
    if aliases is not None and (kind is None or not kind.alias or kind.prefix is None):
        raise ValueError("append cannot take aliases without a kind that uses them")
    aliases = list(aliases) if aliases is not None else None
    if aliases is not None and prepare is None and len(aliases) != len(batch := list(batch)):
        raise ValueError("aliases must name one alias per entry")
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
        entries = list(prepare([entry for _, entry in committed]) if prepare is not None else batch)
        if aliases is not None and len(aliases) != len(entries):
            raise ValueError("aliases must name one alias per entry")
        new, present = ([] if kind is not None else entries), 0
        if kind is not None:
            index = _Committed(path, committed, kind)
            for position, entry in enumerate(entries):
                alias = aliases[position] if aliases is not None else None
                if index.settle(entry, alias):
                    present += 1
                else:
                    new.append(entry)
                    index.add(entry)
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


def _alias_matches(entry: dict, fields: dict) -> bool:
    """Whether a stored entry is the incoming message when the stored entry keeps the id and
    time of the message's completed item instead of its own record's: the record id and the time
    are left out of the comparison."""
    drop = ("message_id", "timestamp")
    return _words_same(
        {k: v for k, v in entry.items() if k not in drop},
        {k: v for k, v in fields.items() if k not in drop},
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


def _words_same(stored: dict, incoming: dict) -> bool:
    """Whether a stored words entry is the incoming one, ignoring the answer's position when
    either side was stored before that position was kept. A row of another kind is not one."""
    if stored.get("kind") != "words":
        return False
    if "index" in stored and "index" in incoming:
        return _same_entry(stored, incoming)
    first = {k: v for k, v in stored.items() if k != "index"}
    second = {k: v for k, v in incoming.items() if k != "index"}
    return _same_entry(first, second)


@dataclass(frozen=True)
class EntryKind:
    """How one ledger tells its entries apart: the key each entry has (None for an entry the
    ledger keeps beside its own kind), when a stored entry is the incoming one, the fields a
    store scans for secrets, its row rules, and for extracted words the identity prefix several
    keys can share, whether an entry may share that prefix with its siblings, and whether a
    stored entry may keep its completed item's id and time."""

    key: Callable[[dict], tuple | None]
    same: Callable[[dict, dict], bool] = lambda stored, incoming: stored == incoming
    scan: tuple[str, ...] = ()
    rules: Row | None = None
    prefix: Callable[[dict], tuple] | None = None
    share_prefix: Callable[[dict], bool] | None = None
    alias: bool = False


class _Committed:
    """The committed entries of one ledger as its kind looks them up: by key, by the shared
    prefix and, when a stored entry may keep its completed item's id, by record."""

    def __init__(self, path: Path, committed: list[tuple[str, dict]], kind: EntryKind) -> None:
        self.path, self.kind = path, kind
        self.by_key: dict[tuple, dict] = {}
        self.by_prefix: dict[tuple, list[dict]] = {}
        self.by_record: dict[tuple, list[dict]] = {}
        for number, (_, entry) in enumerate(committed, start=1):
            self.add(entry, number)

    def add(self, entry: dict, number: int = 0) -> None:
        """Index a committed entry, or one accepted into the batch so a later entry of the same
        batch is settled against it as against a committed entry."""
        kind = self.kind
        try:
            identity = kind.key(entry)
            if identity is not None:
                self.by_key[identity] = entry
            if kind.prefix is not None:
                self.by_prefix.setdefault(kind.prefix(entry), []).append(entry)
            if kind.alias:
                record = (entry.get("agent"), entry.get("session"), entry.get("message_id"))
                self.by_record.setdefault(record, []).append(entry)
        except (KeyError, TypeError) as error:
            raise LedgerFault(self.path, number, f"lacks a field its key needs ({error})") from None

    def settle(self, entry: dict, alias: str | None = None, *, refuse: bool = True) -> bool:
        """Whether the ledger already holds this entry as the same one: True when an equal one is
        stored, False when it is new; RewrittenWords when its identity is stored with a different
        entry. With `refuse` false a different entry under the key is left to the append under the
        lock, so only a shared prefix that cannot hold another entry is refused now."""
        kind = self.kind
        identity = kind.key(entry)
        if identity is None:
            return False
        if kind.prefix is not None:
            prefix = kind.prefix(entry)
            candidates = list(self.by_prefix.get(prefix, ()))
            if kind.alias and alias is not None:
                key = (entry.get("agent"), entry.get("session"), alias)
                candidates += [k for k in self.by_record.get(key, ()) if k not in candidates]
            for known in candidates:
                if kind.same(known, entry):
                    return True
                if kind.alias and alias is not None:
                    if known.get("message_id") == alias and _alias_matches(known, entry):
                        return True
            if candidates and not (kind.share_prefix and kind.share_prefix(entry)):
                raise RewrittenWords(
                    f"{self.path.name}: {prefix!r} is stored with a different entry; "
                    "stored entries are never rewritten"
                )
        if identity in self.by_key:
            if kind.same(self.by_key[identity], entry):
                return True
            if not refuse:
                return False
            raise RewrittenWords(
                f"{self.path.name}: {identity!r} is stored with a different entry; "
                "stored entries are never rewritten"
            )
        return False


def _store(
    path: Path,
    entries: list[dict],
    *,
    kind: EntryKind,
    aliases: list[str | None] | None = None,
    committed: tuple[list[tuple[str, dict]], int],
    deadline: float | None,
    with_entries: bool,
):
    """Store entries once each with secrets redacted, for the ledger its kind describes: refuse a
    malformed entry before scanning, report one already stored present without scanning it again,
    scan only what is new within the deadline, and append what was scanned with its text, hash and
    redaction count. With a deadline (a `time.monotonic()` value), the entries scanned by then are
    stored and Unfinished is raised. Returns (added, present) and, with `with_entries`, every
    entry the ledger holds after the store."""
    if aliases is not None and not (kind.alias and kind.prefix is not None):
        raise ValueError("aliases need a kind that uses them")
    aliases = aliases if aliases is not None else [None] * len(entries)
    fresh: list[tuple[dict, str | None]] = []
    already_present = 0
    if entries:
        checked_rows(entries, kind.rules, StateFault)
        checked_rows([entry for _, entry in committed[0]], kind.rules, StateFault)
        index = _Committed(path, committed[0], kind)
        for entry, alias in zip(entries, aliases, strict=True):
            if index.settle(entry, alias, refuse=False):
                already_present += 1
            else:
                fresh.append((entry, alias))
    texts = [entry[name] for entry, _ in fresh for name in kind.scan if name in entry]
    scanned = redact_texts(texts, deadline) if texts else []
    batch, batch_aliases, cursor = [], [], 0
    for entry, alias in fresh:
        names = [name for name in kind.scan if name in entry]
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
        batch_aliases.append(alias)
    if batch:
        added, already, *held = append(
            path,
            batch,
            kind=kind,
            aliases=batch_aliases if kind.alias and kind.prefix is not None else None,
            seen=committed,
            with_entries=with_entries,
        )
    else:
        added, already = 0, 0
        held = [tuple(entry for _, entry in committed[0])] if with_entries else ()
    if len(batch) < len(fresh):
        raise Unfinished(added, len(fresh) - len(batch))
    if with_entries:
        return added, already_present + already, *held[:1]
    return added, already_present + already


words_kind = EntryKind(
    key=word_key,
    same=_words_same,
    scan=("text", "question"),
    rules=WORDS_ROW,
    prefix=lambda entry: (
        entry.get("agent"),
        entry.get("session"),
        entry.get("message_id"),
        entry.get("timestamp"),
    ),
    share_prefix=lambda entry: _form_answer(entry.get("agent"), entry.get("control")),
    alias=True,
)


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
    committed, size = committed_entries(path)
    entries, aliases = [], []
    for message in messages:
        fields = {
            name: value
            for name, value in asdict(message).items()
            if value is not None and name != "completed_id"
        }
        entries.append({"kind": "words"} | fields)
        aliases.append(getattr(message, "completed_id", None))
    return _store(
        path,
        entries,
        kind=words_kind,
        aliases=aliases,
        committed=(committed, size),
        deadline=deadline,
        with_entries=with_entries,
    )


def question_key(entry: dict) -> tuple | None:
    if not isinstance(entry, dict) or entry.get("kind") not in ("question", "restatement"):
        return None
    return (
        "shown",
        entry["agent"],
        entry["session"],
        entry["message_id"],
        entry["timestamp"],
        entry["position"],
        entry["kind"],
    )


questions_kind = EntryKind(
    key=question_key,
    same=_same_entry,
    scan=("text",),
    rules=QUESTION_ROW,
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
    return _store(
        path,
        wanted,
        kind=questions_kind,
        committed=(committed, size),
        deadline=deadline,
        with_entries=with_entries,
    )
