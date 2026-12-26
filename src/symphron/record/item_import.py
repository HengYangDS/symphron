"""Import an existing body into the items ledger as version 1 of each item."""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING

from symphron import reading

if TYPE_CHECKING:
    from .ledgers import Ledgers

from .item_commands import _apply, _reading_prepare, _stage_body
from .items import (
    ItemFault,
    checked,
    latest_texts,
    normalize_pattern,
    repository_root,
)
from .record import committed_entries, conventions, entries, ledger_lock
from .view import parse_body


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
            _apply(ledgers, body_path, items, texts, batch, readings_pairs, now, staged=staged)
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
    except OSError, ValueError, Exception:
        committed = []
    if committed:
        return
    try:
        reading.replace_file(body_path, data)
    except OSError:
        return
    original.unlink(missing_ok=True)
    for path in (ledgers.items, ledgers.items.with_name(ledgers.items.name + ".head")):
        path.unlink(missing_ok=True)
