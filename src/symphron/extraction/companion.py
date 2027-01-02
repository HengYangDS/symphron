"""An append-only companion file beside a cursor or place: the history sets a read carries
across reads, one JSON list of strings per line, appended and read incrementally."""

from __future__ import annotations

import json
from pathlib import Path

from .. import reading

HISTORY_KEYS = ("message_ids", "item_ids", "triggers")


def read_history(path: Path) -> list[list[str]]:
    """The entries an append-only companion file holds, one JSON list of strings per line; a line
    that is not one is ignored, as a line cut while it was written."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    found: list[list[str]] = []
    for line in text.splitlines():
        try:
            entry = reading.loads(line)
        except ValueError, RecursionError:
            continue
        if (
            isinstance(entry, list)
            and len(entry) >= 2
            and all(isinstance(part, str) for part in entry)
        ):
            found.append(entry)
    return found


def append_history(path: Path, entries: list[list[str]]) -> None:
    """Add entries to an append-only companion file, creating its folder when needed."""
    if not entries:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        for entry in entries:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def codex_history(path: Path) -> dict:
    """The Codex history sets a companion file holds."""
    sets = {"message_ids": set(), "item_ids": set(), "triggers": {}}
    for entry in read_history(path):
        kind, key = entry[0], entry[1]
        if kind == "message_ids" and len(entry) == 2:
            sets["message_ids"].add(key)
        elif kind == "item_ids" and len(entry) == 2:
            sets["item_ids"].add(key)
        elif kind == "triggers" and len(entry) == 3:
            sets["triggers"].setdefault(key, entry[2])
    return sets


def codex_entries(sets: dict) -> list[list[str]]:
    return (
        [["message_ids", item] for item in sorted(sets["message_ids"])]
        + [["item_ids", item] for item in sorted(sets["item_ids"])]
        + [["triggers", turn, trigger] for turn, trigger in sorted(sets["triggers"].items())]
    )


def codex_added(sets: dict, known: dict) -> list[list[str]]:
    held = {tuple(entry) for entry in codex_entries(known)}
    return [entry for entry in codex_entries(sets) if tuple(entry) not in held]


def codex_merged(path: Path, place: dict | None) -> tuple[dict, dict]:
    """The sets from the companion file, and the same sets plus any a legacy place still holds."""
    known = codex_history(path)
    sets = {
        "message_ids": set(known["message_ids"]),
        "item_ids": set(known["item_ids"]),
        "triggers": dict(known["triggers"]),
    }
    if place is not None:
        sets["message_ids"] |= {i for i in place.get("message_ids") or () if isinstance(i, str)}
        sets["item_ids"] |= {i for i in place.get("item_ids") or () if isinstance(i, str)}
        for turn, trigger in (place.get("triggers") or {}).items():
            sets["triggers"].setdefault(turn, trigger)
    return sets, known


def hermes_prior(history_path: Path | None, place: dict | None) -> tuple[set[str] | None, set[str]]:
    """The message ids a Hermes read already returned, from the companion file and any legacy
    place, and the ids the companion file itself holds."""
    legacy = (
        {uid for uid in place["said"] if isinstance(uid, str)}
        if place is not None and isinstance(place.get("said"), list)
        else None
    )
    if history_path is None:
        return (set(legacy) if legacy is not None else None), set()
    from_file = {
        entry[1] for entry in read_history(history_path) if entry[0] == "said" and len(entry) == 2
    }
    prior = from_file | (legacy or set())
    return (prior if prior or legacy is not None else None), from_file
