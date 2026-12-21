"""Import an existing body into the items ledger as version 1 of each item."""

from __future__ import annotations

import os
from pathlib import Path

from .item_commands import _finish_body, _reading_prepare, _stage_body, item_key
from .items import (
    ItemFault,
    checked,
    latest_texts,
    ledger_path,
    normalize_pattern,
    original_path,
    repository_root,
)
from .record import append, conventions, entries, ledger_lock
from .state import reading_key


def adopt(ledgers: Path, body_path: Path, now: str) -> int:
    """Read an existing body into version 1 of each item, keep its original bytes read-only, and
    write the generated body. One path for `record init` and `record import`."""
    from .view import parse_body

    if ledger_path(ledgers).exists():
        raise ItemFault(f"{ledger_path(ledgers)} already exists; the body is already imported")
    if original_path(ledgers).exists():
        raise ItemFault(
            f"{original_path(ledgers)} already exists; move it away before importing the body"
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
    ledgers.mkdir(parents=True, exist_ok=True)
    with ledger_lock(ledgers):
        if ledger_path(ledgers).exists():
            raise ItemFault(f"{ledger_path(ledgers)} already exists; the body is already imported")
        if original_path(ledgers).exists():
            raise ItemFault(
                f"{original_path(ledgers)} already exists; move it away before importing the body"
            )
        try:
            stored = list(entries(ledgers / "readings.jsonl"))
        except OSError as error:
            raise ItemFault(f"the readings ledger cannot be read ({error})") from None
        # refuse a damaged readings ledger, or an entry it cannot read, before writing anything
        _reading_prepare(readings_pairs, now, False)(stored)
        items = {entry["id"]: entry for entry in batch}
        texts = {**latest_texts(ledgers), **dict(readings_pairs)}
        staged = _stage_body(body_path, items, texts)
        original = original_path(ledgers)
        try:
            descriptor = os.open(original, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o444)
        except FileExistsError:
            raise ItemFault(
                f"{original} already exists; move it away before importing the body"
            ) from None
        except OSError as error:
            raise ItemFault(f"the original body {original} cannot be written ({error})") from None
        try:
            remaining = data
            while remaining:
                remaining = remaining[os.write(descriptor, remaining) :]
        except OSError as error:
            os.close(descriptor)
            original.unlink(missing_ok=True)
            raise ItemFault(f"the original body {original} cannot be written ({error})") from None
        except BaseException:
            os.close(descriptor)
            original.unlink(missing_ok=True)
            raise
        os.close(descriptor)
        data_out, target, scratch = staged
        try:
            if batch:
                append(ledger_path(ledgers), batch, key=item_key, lock_held=True)
            if readings_pairs:
                append(
                    ledgers / "readings.jsonl",
                    prepare=_reading_prepare(readings_pairs, now, False),
                    key=reading_key,
                )
        except BaseException:
            scratch.unlink(missing_ok=True)
            raise
        _finish_body(ledgers, target, scratch, data_out, body_path)
    return len(batch)
