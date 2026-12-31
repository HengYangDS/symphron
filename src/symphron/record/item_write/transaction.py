"""The one transaction that moves the items ledger, the generated body and the declared hash
together under the ledger lock: staging, appends, body replacement, declared note, roll-forward,
and the import backup and rollback."""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..ledgers import Ledgers

from ... import reading
from ..items import (
    ItemFault,
    _writer,
    checked,
    compare,
    latest_readings,
    latest_texts,
    load,
    normalize_pattern,
    render,
    repository_root,
    require_ledger,
)
from ..record import (
    LedgerFault,
    append,
    committed_entries,
    conventions,
    entries,
    ledger_lock,
)
from ..state import Reading, reading_entry, reading_key
from ..view import parse_body


def item_key(entry: dict) -> tuple | None:
    if entry.get("kind") != "item":
        return None
    return ("item", entry["id"], entry["version"])


def _reading_prepare(pairs: list[tuple[str, str]], now: str, refuse_same: bool):
    """Build the next reading version of each id whose text differs from the latest stored one."""

    def prepare(stored: list[dict]) -> list[dict]:
        latest = latest_readings(stored)
        made = []
        for ident, text in pairs:
            have = latest.get(ident)
            if have is not None and have[1] == text:
                if refuse_same:
                    raise ItemFault(f"the reading of {ident} is unchanged")
                continue
            version = (have[0] if have else 0) + 1
            latest[ident] = (version, text)
            made.append(reading_entry(Reading(ident, version, text, now)))
        return made

    return prepare


def _store_readings(
    ledgers: Ledgers, pairs: list[tuple[str, str]], now: str, *, refuse_same: bool
) -> list[int]:
    """Append the next reading version of every pair in one append; return their numbers."""
    versions: list[int] = []
    inner = _reading_prepare(pairs, now, refuse_same)

    def prepare(stored: list[dict]) -> list[dict]:
        batch = inner(stored)
        versions.extend(entry["version"] for entry in batch)
        return batch

    append(ledgers.readings, prepare=prepare, key=reading_key)
    return versions


def update_declared(ledgers: Ledgers, data: bytes) -> None:
    """Keep the declaration's body hash equal to the body just written."""
    path = ledgers.declared
    try:
        kept = reading.loads(path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        kept = {}
    if not isinstance(kept, dict):
        kept = {}
    kept["body"] = "sha256:" + hashlib.sha256(data).hexdigest()
    try:
        reading.replace_file(path, (json.dumps(kept) + "\n").encode("utf-8"))
    except OSError as error:
        raise ItemFault(f"the declaration note {path} cannot be written ({error})") from None


def _stage_body(
    body_path: Path, items: dict[str, dict], readings: dict
) -> tuple[bytes, Path, Path]:
    """Write the rendered body to a scratch file beside the body; the ledger is not touched yet."""
    try:
        data = render(items, readings).encode("utf-8")
    except UnicodeEncodeError as error:
        raise ItemFault(f"the body cannot be written as UTF-8 ({error})") from None
    try:
        target, scratch = reading.stage_file(body_path, data)
    except OSError as error:
        raise ItemFault(f"the body {body_path} cannot be written ({error})") from None
    return data, target, scratch


def _roll_forward(ledgers: Ledgers, body_path: Path) -> str | None:
    """After a failure past the first append, make the body agree with whatever the ledger holds;
    return why it could not, or None."""
    try:
        data = render(load(ledgers), latest_texts(ledgers)).encode("utf-8")
        reading.replace_file(body_path, data)
        update_declared(ledgers, data)
    except Exception as error:
        return str(error)
    return None


def _finish_body(
    ledgers: Ledgers, target: Path, scratch: Path, data: bytes, body_path: Path
) -> None:
    try:
        os.replace(scratch, target)
    except OSError as error:
        scratch.unlink(missing_ok=True)
        raise ItemFault(
            f"the body {body_path} cannot be replaced ({error}); the ledger holds the new "
            "version; run `symphron record render --record NAME`",
            impact="the ledger holds the new version",
        ) from None
    try:
        update_declared(ledgers, data)
    except ItemFault as error:
        raise ItemFault(
            f"{error}; the ledger and the body hold the new version; once the note can be "
            "written, run `symphron record render --record NAME`",
            impact="the ledger and the body hold the new version",
        ) from None


def _apply(
    ledgers: Ledgers,
    body_path: Path,
    items: dict,
    texts: dict,
    item_batch: list[dict],
    reading_pairs: list[tuple[str, str]],
    now: str,
    *,
    refuse_same: bool = False,
    staged: tuple[bytes, Path, Path] | None = None,
) -> list[int]:
    """Stage the body (or take it already staged), append the item versions and reading versions,
    then replace the body and its declared hash. A failure before the items append commits writes
    nothing; a failure after it puts the body back in step with the ledger before the error is
    raised."""
    data, target, scratch = staged if staged is not None else _stage_body(body_path, items, texts)
    versions: list[int] = []
    if item_batch or not ledgers.items.exists():
        try:
            append(ledgers.items, item_batch, key=item_key, lock_held=True)
        except BaseException:
            scratch.unlink(missing_ok=True)
            raise
    try:
        if reading_pairs:
            versions = _store_readings(ledgers, reading_pairs, now, refuse_same=refuse_same)
    except BaseException as error:
        scratch.unlink(missing_ok=True)
        if item_batch:
            stale = _roll_forward(ledgers, body_path)
            if stale is not None:
                error.impact = (
                    "the item was changed; its reading was not recorded; the body or its "
                    f"declared note is not in step with the ledger ({stale}); run "
                    "`symphron record render --record NAME`"
                )
            elif not getattr(error, "impact", None):
                error.impact = "the item was changed; its reading was not recorded"
        raise
    _finish_body(ledgers, target, scratch, data, body_path)
    return versions


def _guard_body(ledgers: Ledgers, body_path: Path, items: dict, readings: dict, name=None) -> None:
    try:
        data = body_path.read_bytes()
    except FileNotFoundError:
        text = None
    except OSError as error:
        raise ItemFault(f"the body {body_path} cannot be read ({error})") from None
    else:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = "\ufffd"
    found = compare(text, render(items, readings))
    if found:
        hint = (
            f"symphron record render --record {name}"
            if name
            else "symphron record render --record NAME"
        )
        raise ItemFault(
            "the body was changed outside the product:\n  "
            + "\n  ".join(found)
            + f"\nrun `{hint}`, which writes the body from the ledger and keeps an edited one "
            "beside the ledgers, then make the change with `symphron item`"
        )


@contextlib.contextmanager
def _locked(ledgers: Ledgers):
    """Hold the ledger folder's write lock for a whole command."""
    require_ledger(ledgers)
    with ledger_lock(ledgers):
        yield


@contextlib.contextmanager
def _editing(ledgers: Ledgers, body_path: Path, by: dict):
    """Hold the ledger lock for one item change and refuse a hand-edited body or a writer the
    ledger does not know; then give the loaded items and their latest readings."""
    with _locked(ledgers):
        items, texts = load(ledgers), latest_texts(ledgers)
        _guard_body(ledgers, body_path, items, texts)
        if not _writer(by):
            raise ItemFault("a writer is not one the ledger knows")
        yield items, texts


def _keep_replaced(ledgers: Ledgers, body_path: Path, generated: bytes) -> Path | None:
    """Keep a body that differs from the generated one beside the ledgers, named by its content."""
    try:
        data = body_path.read_bytes()
    except FileNotFoundError:
        return None
    except OSError as error:
        raise ItemFault(f"the body {body_path} cannot be read ({error})") from None
    if data == generated:
        return None
    kept = ledgers / f"body.replaced-{hashlib.sha256(data).hexdigest()[:12]}.md"
    try:
        reading.replace_file(kept, data)
    except OSError as error:
        raise ItemFault(f"the edited body cannot be kept at {kept} ({error})") from None
    return kept


def prepare_adoption(body_path: Path, now: str) -> tuple[list[dict], list[tuple[str, str]]]:
    """The item entries and reading pairs adopting `body_path` would write, or the fault that
    refuses the body; nothing is written."""
    try:
        data = body_path.read_bytes()
    except OSError as error:
        raise ItemFault(f"the body {body_path} cannot be read ({error})") from None
    try:
        parsed = parse_body(data.decode("utf-8"))
    except UnicodeDecodeError as error:
        raise ItemFault(f"the body {body_path} is not UTF-8 ({error})") from None
    rules = conventions()["body"]
    applies_label = rules["applies_label"]
    anchor = repository_root(body_path)
    batch, readings_pairs = [], []
    for item in parsed:
        fields = {k: v for k, v in item.fields.items() if k != rules["reading_label"]}
        applies = None
        if applies_label in fields:
            value = fields.pop(applies_label)
            patterns = [part.strip() for part in value.split(",") if part.strip()]
            if not patterns:
                raise ItemFault(f"item {item.id} has an empty {applies_label}")
            applies = [normalize_pattern(pattern, anchor) for pattern in patterns]
        batch.append(
            checked(
                {
                    "kind": "item",
                    "id": item.id,
                    "version": 1,
                    "level": item.level,
                    "state": item.state,
                    "fields": fields,
                    **({"applies": applies} if applies else {}),
                    "action": "create",
                    "at": now,
                    "by": {"rule": "import", "version": 1},
                },
                f"item {item.id}",
            )
        )
        if item.reading:
            readings_pairs.append((item.id, item.reading))
    return batch, readings_pairs


def prepare_new(body_path: Path) -> None:
    """Whether an empty body can be staged beside `body_path`; the scratch is removed."""
    _stage_body(body_path, {}, {})[2].unlink(missing_ok=True)


def adopt(ledgers: Ledgers, body_path: Path, now: str) -> int:
    """Read an existing body into version 1 of each item, keep its original bytes read-only, and
    write the generated body. One path for `record init` and `record import`."""
    if ledgers.items.exists():
        raise ItemFault(f"{ledgers.items} already exists; the body is already imported")
    if ledgers.original.exists():
        raise ItemFault(
            f"{ledgers.original} already exists; move it away before importing the body"
        )
    try:
        data = body_path.read_bytes()
    except OSError as error:
        raise ItemFault(f"the body {body_path} cannot be read ({error})") from None
    batch, readings_pairs = prepare_adoption(body_path, now)
    ledgers.folder.mkdir(parents=True, exist_ok=True)
    with ledger_lock(ledgers):
        if ledgers.items.exists():
            raise ItemFault(f"{ledgers.items} already exists; the body is already imported")
        if ledgers.original.exists():
            raise ItemFault(
                f"{ledgers.original} already exists; move it away before importing the body"
            )
        try:
            stored = list(entries(ledgers.readings))
        except OSError as error:
            raise ItemFault(f"the readings ledger cannot be read ({error})") from None
        # refuse a damaged readings ledger, or an entry it cannot read, before writing anything
        _reading_prepare(readings_pairs, now, False)(stored)
        items = {entry["id"]: entry for entry in batch}
        texts = {**latest_texts(ledgers), **dict(readings_pairs)}
        staged = _stage_body(body_path, items, texts)
        original = ledgers.original
        scratch = staged[2]
        try:
            descriptor = os.open(original, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400)
        except FileExistsError:
            scratch.unlink(missing_ok=True)
            raise ItemFault(
                f"{original} already exists; move it away before importing the body"
            ) from None
        except OSError as error:
            scratch.unlink(missing_ok=True)
            raise ItemFault(f"the original body {original} cannot be written ({error})") from None
        try:
            remaining = data
            while remaining:
                remaining = remaining[os.write(descriptor, remaining) :]
            os.fsync(descriptor)
        except OSError as error:
            os.close(descriptor)
            original.unlink(missing_ok=True)
            scratch.unlink(missing_ok=True)
            raise ItemFault(f"the original body {original} cannot be written ({error})") from None
        except BaseException:
            os.close(descriptor)
            original.unlink(missing_ok=True)
            scratch.unlink(missing_ok=True)
            raise
        os.close(descriptor)
        try:
            _apply(
                ledgers,
                body_path,
                items,
                texts,
                batch,
                readings_pairs,
                now,
                staged=staged,
            )
        except BaseException:
            _discard_before_commit(ledgers, original, body_path, data)
            raise
    return len(batch)


def _discard_before_commit(ledgers: Ledgers, original: Path, body_path: Path, data: bytes) -> None:
    """After a failed import, put the body back and remove the backup and the ledgers the run
    created when no item was committed, so the import can run again and the record reads as not
    imported. A backup whose body cannot be put back is kept."""
    try:
        committed, _ = committed_entries(ledgers.items)
    except LedgerFault, OSError:
        return
    if committed:
        return
    try:
        reading.replace_file(body_path, data)
    except OSError:
        return
    original.unlink(missing_ok=True)
    for path in (ledgers.items, ledgers.items.with_name(ledgers.items.name + ".head")):
        path.unlink(missing_ok=True)
