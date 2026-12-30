"""The item commands: add, change, read, set_state, withdraw, split, render_body, show_item,
list_items and start. Each takes the record's ledgers and body and performs one item write through
the transaction module."""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..ledgers import Ledgers

from ..items import (
    ItemFault,
    checked,
    latest_texts,
    load,
    normalize_pattern,
    render,
    repository_root,
    require_ledger,
)
from ..record import LedgerFault, conventions, ledger_lock
from ..state import StateFault
from ..view import items_of, read_record
from .transaction import (
    _apply,
    _editing,
    _finish_body,
    _keep_replaced,
    _locked,
    _stage_body,
)
from .validate import (
    _check_choice,
    _check_defects,
    _check_id,
    _reading_text,
    parse_fields,
)


def _snapshot(current: dict, version: int, **changes) -> dict:
    entry = {
        "kind": "item",
        "id": current["id"],
        "version": version,
        "level": current["level"],
        "state": current["state"],
        "fields": dict(current["fields"]),
        "action": current["action"],
        "at": current["at"],
        "by": current["by"],
    }
    if "applies" in current:
        entry["applies"] = list(current["applies"])
    if "applies" in changes:
        if changes["applies"] is None:
            entry.pop("applies", None)
        else:
            entry["applies"] = list(changes["applies"])
        del changes["applies"]
    entry.update(changes)
    return checked(entry, f"item {current['id']} v{version}")


def _applies(patterns: Iterable[str], body_path: Path) -> list[str] | None:
    """The normalized patterns, or None when none are given; a list is never empty."""
    anchor = repository_root(body_path)
    normalized = [normalize_pattern(pattern, anchor) for pattern in patterns]
    return normalized or None


def _current(items: dict, ident: str, *, changeable: bool = False) -> dict:
    current = items.get(ident)
    if current is None:
        raise ItemFault(f"no item {ident} is in the ledger")
    if changeable and current["state"] in ("withdrawn", "replaced"):
        raise ItemFault(f"item {ident} is {current['state']} and cannot be changed")
    return current


def add(
    ledgers: Ledgers,
    body_path: Path,
    *,
    id: str,
    level: str,
    state: str = "active",
    fields: Iterable[str] = (),
    reading: str | None = None,
    applies: Iterable[str] | None = None,
    everywhere: bool = False,
    by: dict,
    now: str,
) -> dict:
    with _editing(ledgers, body_path, by) as (items, texts):
        _check_id(id)
        if id in items:
            raise ItemFault(f"item {id} already exists")
        if applies and everywhere:
            raise ItemFault("give --applies or --everywhere, not both")
        rules = conventions()["body"]
        _check_choice(level, "level", rules["levels"])
        _check_choice(state, "state", rules["states"])
        parsed = parse_fields(fields)
        patterns = None if everywhere else _applies(applies or (), body_path)
        text = None if reading is None else _reading_text(reading)
        _check_defects(id, level, state, parsed, body_path)
        entry = checked(
            {
                "kind": "item",
                "id": id,
                "version": 1,
                "level": level,
                "state": state,
                "fields": parsed,
                **({"applies": patterns} if patterns else {}),
                "action": "create",
                "at": now,
                "by": by,
            },
            f"item {id}",
        )
        new_items = {**items, id: entry}
        new_texts = dict(texts)
        pairs = []
        if text is not None:
            new_texts[id] = text
            pairs.append((id, text))
        _apply(ledgers, body_path, new_items, new_texts, [entry], pairs, now)
        return entry


def change(
    ledgers: Ledgers,
    body_path: Path,
    *,
    id: str,
    level: str | None = None,
    fields: Iterable[str] = (),
    applies: Iterable[str] | None = None,
    everywhere: bool = False,
    by: dict,
    now: str,
) -> dict:
    with _editing(ledgers, body_path, by) as (items, texts):
        current = _current(items, id, changeable=True)
        if applies and everywhere:
            raise ItemFault("give --applies or --everywhere, not both")
        rules = conventions()["body"]
        new_level = current["level"] if level is None else level
        _check_choice(new_level, "level", rules["levels"])
        parsed = parse_fields(fields)
        new_fields = dict(current["fields"])
        new_fields.update(parsed)
        if level is None and not parsed and applies is None and not everywhere:
            raise ItemFault("nothing to change; give --level, --field, --applies or --everywhere")
        new_applies = current.get("applies")
        changes: dict = {}
        if everywhere:
            new_applies = None
            changes["applies"] = None
        elif applies is not None:
            new_applies = _applies(applies, body_path)
            changes["applies"] = new_applies
        if (
            new_level == current["level"]
            and new_fields == current["fields"]
            and new_applies == current.get("applies")
        ):
            raise ItemFault(f"item {id} already holds that")
        _check_defects(id, new_level, current["state"], new_fields, body_path)
        entry = _snapshot(
            current,
            current["version"] + 1,
            level=new_level,
            fields=new_fields,
            action="change",
            at=now,
            by=by,
            **changes,
        )
        _apply(ledgers, body_path, {**items, id: entry}, texts, [entry], [], now)
        return entry


def read(ledgers: Ledgers, body_path: Path, *, id: str, text: str, by: dict, now: str) -> dict:
    with _editing(ledgers, body_path, by) as (items, texts):
        _current(items, id, changeable=True)
        text = _reading_text(text)
        if texts.get(id) == text:
            raise ItemFault(f"the reading of {id} is unchanged")
        new_texts = {**texts, id: text}
        versions = _apply(
            ledgers,
            body_path,
            items,
            new_texts,
            [],
            [(id, text)],
            now,
            refuse_same=True,
        )
        return {"entry": id, "version": versions[0], "text": text}


def set_state(
    ledgers: Ledgers, body_path: Path, *, id: str, state: str, by: dict, now: str
) -> dict:
    with _editing(ledgers, body_path, by) as (items, texts):
        current = _current(items, id, changeable=True)
        rules = conventions()["body"]
        _check_choice(state, "state", rules["states"])
        if state == "withdrawn":
            raise ItemFault("withdraw an item with `item withdraw`")
        if state == current["state"]:
            raise ItemFault(f"item {id} is already {state}")
        _check_defects(id, current["level"], state, current["fields"], body_path)
        entry = _snapshot(
            current, current["version"] + 1, state=state, action="state", at=now, by=by
        )
        _apply(ledgers, body_path, {**items, id: entry}, texts, [entry], [], now)
        return entry


def withdraw(ledgers: Ledgers, body_path: Path, *, id: str, by: dict, now: str) -> dict:
    with _editing(ledgers, body_path, by) as (items, texts):
        current = _current(items, id)
        if current["state"] == "withdrawn":
            raise ItemFault(f"item {id} is already withdrawn")
        entry = _snapshot(
            current,
            current["version"] + 1,
            state="withdrawn",
            action="withdraw",
            at=now,
            by=by,
        )
        _apply(ledgers, body_path, {**items, id: entry}, texts, [entry], [], now)
        return entry


def split(
    ledgers: Ledgers,
    body_path: Path,
    *,
    id: str,
    into: Iterable[str],
    by: dict,
    now: str,
) -> list[dict]:
    with _editing(ledgers, body_path, by) as (items, texts):
        current = _current(items, id, changeable=True)
        children = list(into)
        if len(children) < 2:
            raise ItemFault("split needs at least two new identifiers with --into")
        seen: set[str] = set()
        for child in children:
            _check_id(child)
            if child in seen:
                raise ItemFault(f"item {child} is given twice")
            if child in items:
                raise ItemFault(f"item {child} already exists")
            seen.add(child)
        rules = conventions()["body"]
        copied = {k: v for k, v in current["fields"].items() if k != rules["reading_label"]}
        batch = []
        for child in children:
            # the children inherit the parent's Plan until each is given its own
            _check_defects(
                child,
                current["level"],
                current["state"],
                copied,
                body_path,
                check_plan=False,
            )
            batch.append(
                checked(
                    {
                        "kind": "item",
                        "id": child,
                        "version": 1,
                        "level": current["level"],
                        "state": current["state"],
                        "fields": dict(copied),
                        **({"applies": list(current["applies"])} if "applies" in current else {}),
                        "action": "split",
                        "at": now,
                        "by": by,
                    },
                    f"item {child}",
                )
            )
        batch.append(
            _snapshot(
                current,
                current["version"] + 1,
                state="replaced",
                action="split",
                at=now,
                by=by,
            )
        )
        new_items = dict(items)
        for entry in batch:
            new_items[entry["id"]] = entry
        _apply(ledgers, body_path, new_items, texts, batch, [], now)
        return batch


def render_body(ledgers: Ledgers, body_path: Path) -> tuple[int, Path | None]:
    """Write the body again from the ledger; return the item count and where a differing body,
    such as a hand edit, was kept before it was replaced."""
    with _locked(ledgers):
        items = load(ledgers)
        data, target, scratch = _stage_body(body_path, items, latest_texts(ledgers))
        try:
            kept = _keep_replaced(ledgers, body_path, data)
        except BaseException:
            scratch.unlink(missing_ok=True)
            raise
        try:
            _finish_body(ledgers, target, scratch, data, body_path)
        except ItemFault as error:
            if kept is None:
                raise
            raise ItemFault(
                f"{error}; the edited body is kept at {kept}", impact=error.impact
            ) from None
        return len(items), kept


def show_item(ledgers: Ledgers, body_path: Path, ident: str) -> str:
    """One item as the body writes it, whole, and what the body does not say of it."""
    require_ledger(ledgers)
    items = load(ledgers)
    if ident not in items:
        raise ItemFault(f"no item {ident} in the record")
    trouble = None
    try:
        texts = latest_texts(ledgers)
    except (ItemFault, LedgerFault, StateFault, OSError) as fault:
        texts, trouble = {}, fault
    text = render({ident: items[ident]}, texts).split("\n\n", 1)[1].rstrip("\n")
    item = next(found for found in items_of(items, texts) if found.id == ident)
    if trouble is not None:
        standing = f"How it stands cannot be told: {trouble}"
    else:
        try:
            standing = read_record(body_path, ledgers).standing(item)
        except (StateFault, LedgerFault, OSError) as fault:
            standing = f"How it stands cannot be told: {fault}"
    return f"{text}\n\n{standing}" if standing else text


def list_items(ledgers: Ledgers) -> list[dict]:
    """One entry per item in ledger order: its id, level, state and where it applies."""
    require_ledger(ledgers)
    return [
        {
            "id": ident,
            "level": entry["level"],
            "state": entry["state"],
            "applies": entry.get("applies") or None,
        }
        for ident, entry in load(ledgers).items()
    ]


def start(ledgers: Ledgers, body_path: Path) -> None:
    """Create an empty items ledger, the generated empty body and the declaration's body hash."""
    ledgers.folder.mkdir(parents=True, exist_ok=True)
    if ledgers.items.exists():
        raise ItemFault(f"{ledgers.items} already exists; start only an empty record")
    staged = _stage_body(body_path, {}, {})
    try:
        descriptor = os.open(ledgers.items, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        staged[2].unlink(missing_ok=True)
        raise ItemFault(f"{ledgers.items} already exists; start only an empty record") from None
    except OSError as error:
        staged[2].unlink(missing_ok=True)
        raise ItemFault(f"the items ledger {ledgers.items} cannot be written ({error})") from None
    os.close(descriptor)
    try:
        with ledger_lock(ledgers):
            _apply(ledgers, body_path, {}, {}, [], [], "", staged=staged)
    except BaseException:
        try:
            replaced = body_path.read_bytes() == staged[0]
        except OSError:
            replaced = False
        if not replaced:
            for path in (
                ledgers.items,
                ledgers.items.with_name(ledgers.items.name + ".head"),
            ):
                path.unlink(missing_ok=True)
        raise
