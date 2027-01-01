"""What is new in a record for a session, by what the session was told of each item before."""

from __future__ import annotations

import hashlib
import json

from .view import Item, RecordRead

NAMED = 40  # how many items one line names; of those that left, the next prompt names more
# The agreement that changes what an agent may rest on. The states between, such as awaiting an
# answer, follow from its own restatement and are no news to it.
SETTLED = ("confirmed", "corrected", "void")


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value).encode("utf-8")).hexdigest()[:12]


def _mark(record: RecordRead, item: Item) -> list[str]:
    """What a session is told of an item, whole and not as excerpts, and where the item applies."""
    state = record.latest.get(item.id)
    in_force = {shown.id for shown in record.in_force}
    near = [[i for i in idents if i in in_force] for idents in (item.serves, item.limited_by)]
    told = [
        [item.level, item.state],
        [(quote, bool(record.verified[(item.id, quote)])) for quote in item.quotes],
        [*near, item.reading],
        state.state if state is not None and state.state in SETTLED else None,
    ]
    return [_digest(told), _digest(record.loaded[item.id].get("applies"))]


def held_items(record: RecordRead) -> dict[str, list[str]]:
    """What a session holds of the record once it received the projection. An item cut from it
    counts as held: the header counts it, and it is told when it changes."""
    return {item.id: _mark(record, item) for item in record.shown}


def _named(says: str, names: list[str]) -> list[str]:
    more = f" and {len(names) - NAMED} more" if len(names) > NAMED else ""
    return [f"{says}: {', '.join(names[:NAMED])}{more}."] if names else []


def changes(
    record: RecordRead, held: dict[str, list[str]], beside: set[str] | None = None
) -> tuple[list[str], list[str], list[str], dict[str, list[str]]]:
    """What is new to a session that holds `held`: the lines of the items it does not hold or
    holds otherwise; a line naming those it holds that left force or apply elsewhere now; a line
    naming those it holds that changed, for when their own lines do not fit; and what it holds
    once told, in which an item that was only counted stays, to be named next."""
    now = held_items(record)
    in_force = {item.id: item for item in record.in_force}
    changed = [item for item in record.shown if held.get(item.id, [None])[0] != now[item.id][0]]
    left = {}
    for ident, before in held.items():
        if ident in now:
            continue
        if ident not in in_force:
            left[ident] = record.loaded.get(ident, {}).get("state", "not in the record")
            continue
        # it came with another directory or a path a prompt named, and the session still holds it
        mark = _mark(record, in_force[ident])
        if mark[1] != before[1]:
            left[ident] = "applies elsewhere"
            continue
        if mark[0] != before[0]:
            changed.append(in_force[ident])
        now[ident] = mark
    now |= {ident: held[ident] for ident in list(left)[NAMED:]}
    if beside is not None:
        beside = (set(beside) | {item.id for item in changed}) & record.ids
    lines = [record.line(item, level=True, beside=beside) for item in changed]
    gone = _named("No longer in force here", [f"{ident} ({why})" for ident, why in left.items()])
    known = [item.id for item in changed if item.id in held]
    return lines, gone, _named("Changed since it was shown", known), now
