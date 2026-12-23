"""What is new in a record for a session, by what the session was told of each item before."""

from __future__ import annotations

import hashlib
import json

from .view import Item, RecordRead

NAMED = 40  # how many items that left are named before the rest is counted


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value).encode("utf-8")).hexdigest()[:12]


def _mark(record: RecordRead, item: Item) -> list[str]:
    """What a session is told of an item: its lines with the words and the reading behind their
    excerpts, and where the item applies."""
    told = [record.lines(item), item.quotes, item.reading]
    return [_digest(told), _digest(record.loaded[item.id].get("applies"))]


def held_items(record: RecordRead) -> dict[str, list[str]]:
    """What a session holds of the record once it received the projection. An item cut from it
    counts as held: the header counts it, and it is told when it changes."""
    return {item.id: _mark(record, item) for item in record.shown}


def changes(record: RecordRead, held: dict[str, list[str]]) -> tuple[list[str], str, dict]:
    """The lines of the items that are new to the session or differ from what it holds, a line
    naming those it holds that left force or apply elsewhere now, and what it holds once told."""
    now = held_items(record)
    in_force = {item.id: item for item in record.in_force}
    changed = [item for item in record.shown if held.get(item.id, [None])[0] != now[item.id][0]]
    left = []
    for ident, before in held.items():
        if ident in now:
            continue
        if ident not in in_force:
            state = record.loaded[ident]["state"] if ident in record.loaded else "not in the record"
            left.append(f"{ident} ({state})")
            continue
        # it came with another directory or a path a prompt named, and the session still holds it
        mark = _mark(record, in_force[ident])
        if mark[1] != before[1]:
            left.append(f"{ident} (applies elsewhere)")
            continue
        if mark[0] != before[0]:
            changed.append(in_force[ident])
        now[ident] = mark
    lines = []
    if changed:
        shown = [record.lines(item) for item in changed]
        lines = [
            "## Basis",
            *(line for basis, _ in shown for line in basis),
            "## To confirm",
            *(line for _, confirm in shown for line in confirm),
        ]
    more = f" and {len(left) - NAMED} more" if len(left) > NAMED else ""
    gone = f"No longer in force: {', '.join(left[:NAMED])}{more}." if left else ""
    return lines, gone, now
