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
import tempfile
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
    file."""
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
    with_entries: bool = False,
):
    """Append entries under an exclusive lock, waited for at most `wait` seconds (LedgerBusy after
    that). With `prepare`, the batch is made under the lock from the committed entries, so what it
    decides from them is still true when it is written. With `key`, an entry whose key is stored
    with the same entry adds nothing, and one stored with a different entry stops the whole batch.
    `seen` is an earlier `committed_entries` read of this ledger (its entries with their line
    hashes, and their length); it is used instead of reading the ledger again when the head still
    pins it, and cannot be given with `prepare`, whose batch is decided under the lock from the
    committed entries. Bytes left after the committed lines by an interrupted append are moved to
    `<ledger>.uncommitted` first. Every line is encoded before anything is written, and written with
    one call, so a failure writes nothing. Returns (added, already present), and with `with_entries`
    also every entry the ledger holds after this call, as a tuple."""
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


def word_key(entry: dict) -> tuple:
    """What identifies a message: its agent, session, record id and time; for an answer of a form,
    which answers several questions in one record, its question and, when stored, the answer's
    position among the form's answers, which redaction cannot merge."""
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


def _redaction() -> dict:
    return conventions()["redaction"]


def _scanner() -> str | None:
    return shutil.which(_redaction()["scanner"])


def redacted_matches(stored: str, raw: str) -> bool:
    """Whether `raw` is `stored` with each redaction mark standing for any text. The literal
    pieces between the marks are found in order, so the cost stays linear in the text."""
    before, found, after = _redaction()["mark"].partition("{rule}")
    if not found:
        return stored == raw
    pieces, end, pos = [], 0, 0
    while (start := stored.find(before, pos)) >= 0:
        stop = stored.find(after, start + len(before) + 1)
        if stop < 0:
            break  # no later start can find a closing after either
        pieces.append(stored[end:start])
        end = pos = stop + len(after)
    if not pieces:
        return stored == raw
    pieces.append(stored[end:])
    first, last = pieces[0], pieces[-1]
    if len(raw) < len(first) + len(last):
        return False
    if not (raw.startswith(first) and raw.endswith(last)):
        return False
    pos, stop = len(first), len(raw) - len(last)
    for piece in pieces[1:-1]:
        at = raw.find(piece, pos, stop)
        if at < 0:
            return False
        pos = at + len(piece)
    return True


def redact_texts(texts: list[str], deadline: float | None = None) -> list[tuple[str, int]]:
    """Each text with every secret the scanner finds replaced by a mark naming its rule, and the
    number of places replaced. The texts go to the scanner in batches of the declared size, with
    the packaged configuration from an empty directory, so neither the working directory nor its
    environment nor an allow comment in the text decides what is found; a scanner that cannot run
    raises RedactionUnavailable. Every secret any batch reports is replaced in every text scanned.
    With a deadline (a `time.monotonic()` value), scanning stops there, at a batch boundary or
    before another text is replaced, and the texts finished so far are returned, so the result may
    be shorter than `texts`; a run cut short by the deadline is the deadline reached, while a run
    that outlasts the scanner's own limit is a scanner that did not finish."""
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
    config = str(resources.files("symphron") / "gitleaks-rules.toml")
    size, secrets, scanned = int(rules["batch_texts"]), set(), []
    with tempfile.TemporaryDirectory() as empty:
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
                        "--config",
                        config,
                        "--ignore-gitleaks-allow",
                    ],
                    input="\n".join(batch),
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    cwd=empty,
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
            secrets.update((f["Secret"], f["RuleID"]) for f in findings if f.get("Secret"))
            scanned.extend(batch)
    secrets = sorted(secrets, key=lambda pair: -len(pair[0]))
    out = []
    for text in scanned:
        if out and left() <= 0:
            break
        redacted, places = text, 0
        for secret, rule in secrets:
            count = redacted.count(secret)
            if count:
                redacted = redacted.replace(secret, rules["mark"].format(rule=rule))
                places += count
        out.append((redacted, places))
    return out


def word_matches(entry: dict, fields: dict) -> bool:
    """Whether a stored words entry is the incoming message: identical when it was stored without
    a redaction, or the same when each redaction mark of the stored entry stands for any text."""
    if "index" not in entry:
        # a form answer stored before its position was kept holds its raw question, which tells
        # the answers apart
        fields = {name: value for name, value in fields.items() if name != "index"}
    plain = {"kind": "words"} | fields | {"redacted": 0}
    if entry.get("redacted") == 0:
        return entry == plain
    kept = ("text", "question", "sha256")
    stored = {k: v for k, v in entry.items() if k not in (*kept, "redacted")}
    incoming = {"kind": "words", **{k: v for k, v in fields.items() if k not in kept}}
    if stored != incoming or ("question" in entry) != ("question" in fields):
        return False
    if "question" in entry and not redacted_matches(entry["question"], fields["question"]):
        return False
    return redacted_matches(entry["text"], fields["text"])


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
    for message in messages:
        if hashlib.sha256(message.text.encode("utf-8")).hexdigest() != message.sha256:
            raise ValueError(
                f"message {message.message_id!r} carries a hash that is not the hash of its text"
            )
    committed, size = committed_entries(path)
    stored: dict[tuple, list[dict]] = {}
    for _, entry in committed:
        identity = (
            entry.get("agent"),
            entry.get("session"),
            entry.get("message_id"),
            entry.get("timestamp"),
        )
        stored.setdefault(identity, []).append(entry)
    fresh, present = [], 0
    for message in messages:
        fields = {name: value for name, value in asdict(message).items() if value is not None}
        identity = (
            fields.get("agent"),
            fields.get("session"),
            fields.get("message_id"),
            fields.get("timestamp"),
        )
        candidates = stored.get(identity, [])
        matched = any(word_matches(entry, fields) for entry in candidates)
        if matched:
            present += 1
            continue
        is_form = _form_answer(fields.get("agent"), fields.get("control"))
        if candidates and not is_form:
            raise RewrittenWords(
                f"{path.name}: {identity!r} is stored with a different entry; "
                "stored entries are never rewritten"
            )
        fresh.append((message, fields))
    if fresh:
        from .state import WORDS_FIELDS, checked_rows

        checked_rows([{"kind": "words"} | fields for _, fields in fresh], "words", WORDS_FIELDS)
    texts = []
    for _, fields in fresh:
        texts.append(fields["text"])
        if "question" in fields:
            texts.append(fields["question"])
    scanned = redact_texts(texts, deadline) if texts else []
    batch, cursor, done = [], 0, 0
    for _, fields in fresh:
        needs = 1 + ("question" in fields)
        if cursor + needs > len(scanned):
            break
        taken = scanned[cursor : cursor + needs]
        cursor += needs
        done += 1
        text, places = taken[0]
        if "question" in fields:
            fields["question"], question_places = taken[1]
            places += question_places
        fields |= {
            "text": text,
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "redacted": places,
        }
        batch.append({"kind": "words"} | fields)
    if batch:
        added, already, *held = append(
            path, batch, key=word_key, seen=(committed, size), with_entries=with_entries
        )
    else:
        added, already, held = 0, 0, [tuple(entry for _, entry in committed)]
    if done < len(fresh):
        raise Unfinished(added, len(fresh) - done)
    return (added, present + already, *held[:1]) if with_entries else (added, present + already)
