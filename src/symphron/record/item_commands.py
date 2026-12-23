"""Commands that change the items ledger: add, change, read, state, withdraw, split, and the
one-time import of an existing body. Each validates and writes under the ledger's lock."""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

from .. import reading
from .item_fields import (
    _check_choice,
    _check_defects,
    _check_id,
    _reading_text,
    parse_fields,
)
from .items import (
    ItemFault,
    _is_number,
    _writer,
    checked,
    compare,
    latest_texts,
    ledger_path,
    load,
    normalize_pattern,
    render,
    repository_root,
    require_ledger,
)
from .record import append, conventions, ledger_lock
from .state import Reading, reading_entry, reading_key

STAMP = "%Y-%m-%dT%H:%M:%SZ"


def _now() -> str:
    return datetime.now(UTC).strftime(STAMP)


def item_key(entry: dict) -> tuple:
    return ("item", entry["id"], entry["version"])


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


def _stage_body(
    body_path: Path, items: dict[str, dict], readings: dict
) -> tuple[bytes, Path, Path]:
    """Write the rendered body to a scratch file beside the body; the ledger is not touched yet."""
    data = render(items, readings).encode("utf-8")
    try:
        target, scratch = reading.stage_file(body_path, data)
    except OSError as error:
        raise ItemFault(f"the body {body_path} cannot be written ({error})") from None
    return data, target, scratch


def _roll_forward(ledgers: Path, body_path: Path) -> None:
    """After a failure past the first append, make the body agree with whatever the ledger holds."""
    try:
        data = render(load(ledgers), latest_texts(ledgers)).encode("utf-8")
        reading.replace_file(body_path, data)
        update_declared(ledgers, data)
    except Exception:
        pass


def _finish_body(ledgers: Path, target: Path, scratch: Path, data: bytes, body_path: Path) -> None:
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
    ledgers: Path,
    body_path: Path,
    items: dict,
    texts: dict,
    item_batch: list[dict],
    reading_pairs: list[tuple[str, str]],
    now: str,
    *,
    refuse_same: bool = False,
) -> list[int]:
    """Stage the body, append the item versions and reading versions, then replace the body and
    its declared hash. A failure before the first append writes nothing; a failure after it puts
    the body back in step with the ledger before the error is raised."""
    data, target, scratch = _stage_body(body_path, items, texts)
    versions: list[int] = []
    try:
        if item_batch:
            append(ledger_path(ledgers), item_batch, key=item_key, lock_held=True)
        for ident, text in reading_pairs:
            versions.append(_store_reading(ledgers, ident, text, now, refuse_same=refuse_same))
    except BaseException:
        scratch.unlink(missing_ok=True)
        _roll_forward(ledgers, body_path)
        raise
    _finish_body(ledgers, target, scratch, data, body_path)
    return versions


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
            + f"\nrun `{hint}`, which writes the body from the ledger and keeps an edited one "
            "beside the ledgers, then make the change with `symphron item`"
        )


@contextlib.contextmanager
def _locked(ledgers: Path):
    """Hold the ledger folder's write lock for a whole command."""
    require_ledger(ledgers)
    with ledger_lock(ledgers):
        yield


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
    ledgers: Path,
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
    with _locked(ledgers):
        items, texts = load(ledgers), latest_texts(ledgers)
        _guard_body(ledgers, body_path, items, texts)
        if not _writer(by):
            raise ItemFault("a writer is not one the ledger knows")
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
    ledgers: Path,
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
    with _locked(ledgers):
        items, texts = load(ledgers), latest_texts(ledgers)
        _guard_body(ledgers, body_path, items, texts)
        if not _writer(by):
            raise ItemFault("a writer is not one the ledger knows")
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


def read(ledgers: Path, body_path: Path, *, id: str, text: str, by: dict, now: str) -> dict:
    with _locked(ledgers):
        items, texts = load(ledgers), latest_texts(ledgers)
        _guard_body(ledgers, body_path, items, texts)
        if not _writer(by):
            raise ItemFault("a writer is not one the ledger knows")
        _current(items, id, changeable=True)
        text = _reading_text(text)
        if texts.get(id) == text:
            raise ItemFault(f"the reading of {id} is unchanged")
        new_texts = {**texts, id: text}
        versions = _apply(
            ledgers, body_path, items, new_texts, [], [(id, text)], now, refuse_same=True
        )
        return {"entry": id, "version": versions[0], "text": text}


def set_state(ledgers: Path, body_path: Path, *, id: str, state: str, by: dict, now: str) -> dict:
    with _locked(ledgers):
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
        entry = _snapshot(
            current, current["version"] + 1, state=state, action="state", at=now, by=by
        )
        _apply(ledgers, body_path, {**items, id: entry}, texts, [entry], [], now)
        return entry


def withdraw(ledgers: Path, body_path: Path, *, id: str, by: dict, now: str) -> dict:
    with _locked(ledgers):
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
        _apply(ledgers, body_path, {**items, id: entry}, texts, [entry], [], now)
        return entry


def split(
    ledgers: Path, body_path: Path, *, id: str, into: Iterable[str], by: dict, now: str
) -> list[dict]:
    with _locked(ledgers):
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
            # the children inherit the parent's Plan until each is given its own
            _check_defects(
                child, current["level"], current["state"], copied, body_path, check_plan=False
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


def _keep_replaced(ledgers: Path, body_path: Path, generated: bytes) -> Path | None:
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


def render_body(ledgers: Path, body_path: Path) -> tuple[int, Path | None]:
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


def show_item(ledgers: Path, body_path: Path, ident: str) -> str:
    """One item as the body writes it, whole, and what the body does not say of it."""
    from .state import StateFault
    from .view import parse_body, read_record

    require_ledger(ledgers)
    items = load(ledgers)
    if ident not in items:
        raise ItemFault(f"no item {ident} in the record")
    text = render({ident: items[ident]}, latest_texts(ledgers)).split("\n\n", 1)[1].rstrip("\n")
    paths = [ledgers / f"{kind}.jsonl" for kind in ("words", "questions", "readings")]
    try:
        standing = read_record(body_path, *paths).standing(parse_body(text)[0])
    except StateFault as fault:
        standing = f"How it stands cannot be told: {fault}"
    return f"{text}\n\n{standing}" if standing else text


def list_items(ledgers: Path) -> list[dict]:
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
    with ledger_lock(ledgers):
        _apply(ledgers, body_path, {}, {}, [], [], "")
