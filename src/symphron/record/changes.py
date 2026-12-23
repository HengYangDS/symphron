"""What is new in a record for a session that already holds its projection."""

from __future__ import annotations

from pathlib import Path

from . import destinations
from .items import ledger_path
from .record import conventions, entries
from .registry import local_time
from .view import read_record


def changes(
    body_path: Path,
    ledgers: Path,
    *,
    since: str,
    session: str,
    name: str,
    words: list[dict],
    cwd: str | None = None,
    prompt: str | None = None,
) -> str:
    """The items that apply here and were written at or after `since`, as the projection shows
    them, those that left force, and the session's own messages without a destination; empty when
    nothing is new. The stamps hold seconds, so a change in the second of `since` counts."""
    record = read_record(
        body_path,
        ledgers / "words.jsonl",
        ledgers / "questions.jsonl",
        ledgers / "readings.jsonl",
        words=words,
        cwd=cwd,
        prompt=prompt,
    )
    before, written = {}, set()
    for entry in entries(ledger_path(ledgers)):
        if entry.get("kind") == "item":
            if entry["at"] < since:
                before[entry["id"]] = entry["state"]
            else:
                written.add(entry["id"])
    for entry in entries(ledgers / "readings.jsonl"):
        if entry.get("kind") == "reading" and entry["written_at"] >= since:
            written.add(entry["entry"])
    projected = conventions()["body"]["projected_states"]
    changed = [item for item in record.shown if item.id in written]
    left = [
        f"{ident} ({record.loaded[ident]['state']})"
        for ident, state in before.items()
        if state in projected
        and record.loaded[ident]["state"] not in projected
        and record.applies_here(ident)
    ]
    lines = destinations.section(
        ledgers, name, compact=False, words=words, session=session, others=False
    )
    if changed or left:
        lines.append(
            f"## Changed since {local_time(since)}\n"
            f"Record {body_path}; the other items stand as this conversation last showed them."
        )
    if left:
        lines.append(f"No longer in force: {', '.join(left)}.")
    if changed:
        shown = [record.lines(item) for item in changed]
        lines += ["## Basis", *(line for basis, _ in shown for line in basis)]
        lines += ["## To confirm", *(line for _, confirm in shown for line in confirm)]
    return "\n".join(lines)
