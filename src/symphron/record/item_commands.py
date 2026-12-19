"""Commands that change the items ledger: add, change, read, state, withdraw, split, and the
one-time import of an existing body. Each validates and writes under the ledger's lock."""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

from .. import reading
from .items import (
    ItemFault,
    _is_number,
    _writer,
    checked,
    compare,
    latest_texts,
    ledger_path,
    load,
    original_path,
    render,
)
from .record import append, conventions
from .state import Reading, reading_entry, reading_key

STAMP = "%Y-%m-%dT%H:%M:%SZ"


def _now() -> str:
    return datetime.now(UTC).strftime(STAMP)


def item_key(entry: dict) -> tuple:
    return ("item", entry["id"], entry["version"])


def _require_ledger(ledgers: Path) -> None:
    if not ledger_path(ledgers).exists():
        raise ItemFault(
            "the record has no items ledger; import its body with "
            "`symphron record import --record NAME`"
        )


def _reading_prepare(pairs: list[tuple[str, str]], now: str, refuse_same: bool):
    """Build the next reading version of each id whose text differs from the latest stored one."""

    def prepare(stored: list[dict]) -> list[dict]:
        latest: dict[str, tuple[int, str]] = {}
        for entry in stored:
            if not isinstance(entry, dict) or entry.get("kind") != "reading":
                continue
            key_id, version, have = (
                entry.get("entry"),
                entry.get("version"),
                entry.get("text"),
            )
            if not (isinstance(key_id, str) and _is_number(version)):
                raise ItemFault(f"a readings entry lacks its entry or version: {sorted(entry)}")
            if key_id not in latest or version > latest[key_id][0]:
                latest[key_id] = (version, have if isinstance(have, str) else "")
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


def _store_reading(ledgers: Path, ident: str, text: str, now: str, *, refuse_same: bool) -> int:
    """Append the next reading version under the ledger's lock; return its number."""
    made: dict[str, int] = {}
    inner = _reading_prepare([(ident, text)], now, refuse_same)

    def prepare(stored: list[dict]) -> list[dict]:
        batch = inner(stored)
        if batch:
            made["version"] = batch[0]["version"]
        return batch

    append(ledgers / "readings.jsonl", prepare=prepare, key=reading_key)
    return made.get("version", 0)


def update_declared(ledgers: Path, data: bytes) -> None:
    """Keep the declaration's body hash equal to the body just written."""
    path = ledgers / "declared.json"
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


def _write_body(ledgers: Path, body_path: Path, items: dict[str, dict], readings: dict) -> None:
    data = render(items, readings).encode("utf-8")
    try:
        reading.replace_file(body_path, data)
    except OSError as error:
        raise ItemFault(f"the body {body_path} cannot be written ({error})") from None
    update_declared(ledgers, data)


def _guard_body(ledgers: Path, body_path: Path, items: dict, readings: dict, name=None) -> None:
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
            + f"\nrestore it, or run `{hint}` to write it from the ledger"
        )


def writer(agent: str | None, session: str | None) -> dict:
    if (agent is None) != (session is None):
        raise ItemFault("give both --agent and --session, or neither")
    if agent is None:
        return {"person": True}
    if not agent.strip() or not re.fullmatch(r"[A-Za-z0-9._-]+", session):
        raise ItemFault(f"a writer needs an agent and a session id (found {agent!r}, {session!r})")
    return {"agent": agent, "session": session}


def parse_fields(pairs: Iterable[str]) -> dict[str, str]:
    rules = conventions()["body"]
    out: dict[str, str] = {}
    for pair in pairs:
        if "=" not in pair:
            raise ItemFault(f"a field is given as LABEL=VALUE (found {pair!r})")
        label, value = pair.split("=", 1)
        label, value = label.strip(), value.rstrip()
        if not label or any(ch in label for ch in ":\n\r("):
            raise ItemFault(
                f"a field label cannot be empty or hold ':', '(' or a line break: {label!r}"
            )
        if label == rules["reading_label"]:
            raise ItemFault("set a reading with `item read --text` or `item add --reading`")
        if label == "State":
            raise ItemFault("set a state with `item state --state`")
        if label in out:
            raise ItemFault(f"field {label} is given twice")
        if not value.strip():
            raise ItemFault(f"field {label} has an empty value")
        if "\n" in value or "\r" in value:
            raise ItemFault(f"field {label} holds a line break")
        out[label] = value
    return out


def _check_id(ident: str) -> None:
    if not isinstance(ident, str) or not re.fullmatch(conventions()["body"]["item_id"], ident):
        raise ItemFault(f"identifier {ident!r} is not of the form the markers name")


def _check_choice(value: str, kind: str, allowed: list[str]) -> None:
    if value not in allowed:
        raise ItemFault(f"{kind} {value!r} is not one the conventions know: {', '.join(allowed)}")


def _check_defects(ident: str, level: str, state: str, fields: dict, body_path: Path) -> None:
    from .view import Item, body_defects

    rules = conventions()["body"]
    if state not in rules["projected_states"]:
        return
    found = body_defects([Item(ident, level, state, 0, fields=dict(fields))], body_path)
    if found:
        raise ItemFault("; ".join(found))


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
        **changes,
    }
    return checked(entry, f"item {current['id']} v{version}")


def _current(items: dict, ident: str, *, changeable: bool = False) -> dict:
    current = items.get(ident)
    if current is None:
        raise ItemFault(f"no item {ident} is in the ledger")
    if changeable and current["state"] in ("withdrawn", "replaced"):
        raise ItemFault(f"item {ident} is {current['state']} and cannot be changed")
    return current


def _commit(ledgers: Path, body_path: Path, items: dict, readings: dict, batch: list[dict]):
    append(ledger_path(ledgers), batch, key=item_key)
    for entry in batch:
        items[entry["id"]] = entry
    _write_body(ledgers, body_path, items, readings)


def add(
    ledgers: Path,
    body_path: Path,
    *,
    id: str,
    level: str,
    state: str = "active",
    fields: Iterable[str] = (),
    reading: str | None = None,
    by: dict,
    now: str,
) -> dict:
    _require_ledger(ledgers)
    items, texts = load(ledgers), latest_texts(ledgers)
    _guard_body(ledgers, body_path, items, texts)
    if not _writer(by):
        raise ItemFault("a writer is not one the ledger knows")
    _check_id(id)
    if id in items:
        raise ItemFault(f"item {id} already exists")
    rules = conventions()["body"]
    _check_choice(level, "level", rules["levels"])
    _check_choice(state, "state", rules["states"])
    parsed = parse_fields(fields)
    if reading is not None:
        reading = reading.rstrip() if isinstance(reading, str) else None
        if not reading or not reading.strip():
            raise ItemFault("a reading cannot be empty")
    _check_defects(id, level, state, parsed, body_path)
    entry = checked(
        {
            "kind": "item",
            "id": id,
            "version": 1,
            "level": level,
            "state": state,
            "fields": parsed,
            "action": "create",
            "at": now,
            "by": by,
        },
        f"item {id}",
    )
    append(ledger_path(ledgers), [entry], key=item_key)
    items[id] = entry
    if reading is not None:
        _store_reading(ledgers, id, reading, now, refuse_same=False)
        texts[id] = reading
    _write_body(ledgers, body_path, items, texts)
    return entry


def change(
    ledgers: Path,
    body_path: Path,
    *,
    id: str,
    level: str | None = None,
    fields: Iterable[str] = (),
    by: dict,
    now: str,
) -> dict:
    _require_ledger(ledgers)
    items, texts = load(ledgers), latest_texts(ledgers)
    _guard_body(ledgers, body_path, items, texts)
    if not _writer(by):
        raise ItemFault("a writer is not one the ledger knows")
    current = _current(items, id, changeable=True)
    rules = conventions()["body"]
    new_level = current["level"] if level is None else level
    _check_choice(new_level, "level", rules["levels"])
    parsed = parse_fields(fields)
    new_fields = dict(current["fields"])
    new_fields.update(parsed)
    if level is None and not parsed:
        raise ItemFault("nothing to change; give --level or --field")
    if new_level == current["level"] and new_fields == current["fields"]:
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
    )
    _commit(ledgers, body_path, items, texts, [entry])
    return entry


def read(ledgers: Path, body_path: Path, *, id: str, text: str, by: dict, now: str) -> dict:
    _require_ledger(ledgers)
    items, texts = load(ledgers), latest_texts(ledgers)
    _guard_body(ledgers, body_path, items, texts)
    if not _writer(by):
        raise ItemFault("a writer is not one the ledger knows")
    _current(items, id, changeable=True)
    text = text.rstrip() if isinstance(text, str) else ""
    if not text.strip():
        raise ItemFault("a reading cannot be empty")
    if texts.get(id) == text:
        raise ItemFault(f"the reading of {id} is unchanged")
    version = _store_reading(ledgers, id, text, now, refuse_same=True)
    texts[id] = text
    _write_body(ledgers, body_path, items, texts)
    return {"entry": id, "version": version, "text": text}


def set_state(ledgers: Path, body_path: Path, *, id: str, state: str, by: dict, now: str) -> dict:
    _require_ledger(ledgers)
    items, texts = load(ledgers), latest_texts(ledgers)
    _guard_body(ledgers, body_path, items, texts)
    if not _writer(by):
        raise ItemFault("a writer is not one the ledger knows")
    current = _current(items, id)
    rules = conventions()["body"]
    _check_choice(state, "state", rules["states"])
    if state == "withdrawn":
        raise ItemFault("withdraw an item with `item withdraw`")
    if state == current["state"]:
        raise ItemFault(f"item {id} is already {state}")
    _check_defects(id, current["level"], state, current["fields"], body_path)
    entry = _snapshot(current, current["version"] + 1, state=state, action="state", at=now, by=by)
    _commit(ledgers, body_path, items, texts, [entry])
    return entry


def withdraw(ledgers: Path, body_path: Path, *, id: str, by: dict, now: str) -> dict:
    _require_ledger(ledgers)
    items, texts = load(ledgers), latest_texts(ledgers)
    _guard_body(ledgers, body_path, items, texts)
    if not _writer(by):
        raise ItemFault("a writer is not one the ledger knows")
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
    _commit(ledgers, body_path, items, texts, [entry])
    return entry


def split(
    ledgers: Path, body_path: Path, *, id: str, into: Iterable[str], by: dict, now: str
) -> list[dict]:
    _require_ledger(ledgers)
    items, texts = load(ledgers), latest_texts(ledgers)
    _guard_body(ledgers, body_path, items, texts)
    if not _writer(by):
        raise ItemFault("a writer is not one the ledger knows")
    current = _current(items, id, changeable=True)
    children = list(into)
    if len(children) < 2:
        raise ItemFault("split needs at least two new identifiers with --into")
    seen: set[str] = set()
    for child in children:
        _check_id(child)
        if child in items or child in seen:
            raise ItemFault(f"item {child} already exists")
        seen.add(child)
    rules = conventions()["body"]
    copied = {k: v for k, v in current["fields"].items() if k != rules["reading_label"]}
    batch = []
    for child in children:
        _check_defects(child, current["level"], current["state"], copied, body_path)
        batch.append(
            checked(
                {
                    "kind": "item",
                    "id": child,
                    "version": 1,
                    "level": current["level"],
                    "state": current["state"],
                    "fields": dict(copied),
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
    _commit(ledgers, body_path, items, texts, batch)
    return batch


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
    batch, readings_pairs = [], []
    for item in parsed:
        fields = {k: v for k, v in item.fields.items() if k != rules["reading_label"]}
        batch.append(
            checked(
                {
                    "kind": "item",
                    "id": item.id,
                    "version": 1,
                    "level": item.level,
                    "state": item.state,
                    "fields": fields,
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
    descriptor = os.open(original_path(ledgers), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o444)
    try:
        remaining = data
        while remaining:
            remaining = remaining[os.write(descriptor, remaining) :]
    finally:
        os.close(descriptor)
    append(ledger_path(ledgers), batch, key=item_key)
    if readings_pairs:
        append(
            ledgers / "readings.jsonl",
            prepare=_reading_prepare(readings_pairs, now, False),
            key=reading_key,
        )
    _write_body(ledgers, body_path, load(ledgers), latest_texts(ledgers))
    return len(batch)


def render_body(ledgers: Path, body_path: Path) -> int:
    """Write the body again from the ledger, replacing a hand edit; return the item count."""
    _require_ledger(ledgers)
    items = load(ledgers)
    _write_body(ledgers, body_path, items, latest_texts(ledgers))
    return len(items)


def start(ledgers: Path, body_path: Path) -> None:
    """Create an empty items ledger, the generated empty body and the declaration's body hash."""
    ledgers.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(ledger_path(ledgers), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise ItemFault(
            f"{ledger_path(ledgers)} already exists; start only an empty record"
        ) from None
    except OSError as error:
        raise ItemFault(
            f"the items ledger {ledger_path(ledgers)} cannot be written ({error})"
        ) from None
    os.close(descriptor)
    _write_body(ledgers, body_path, {}, {})
