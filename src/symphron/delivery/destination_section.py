"""The lines a client is told about the person's own typed messages that still have no
destination."""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

from ..extraction import conventions
from ..record.destinations import awaiting
from ..record.paths import local_minute

if TYPE_CHECKING:
    from ..record import Ledgers


def _excerpt(text: object, limit: int) -> str:
    if not isinstance(text, str):
        return ""
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[:limit] + " […]"


def _excerpt(text: object, limit: int) -> str:
    if not isinstance(text, str):
        return ""
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[:limit] + " […]"


def section(
    ledgers: Ledgers,
    name: str,
    *,
    agent: str,
    session: str,
    words: Iterable[dict] | None = None,
    told: Iterable[str] | None = None,
) -> tuple[list[str], list[str]]:
    """The lines on the person's own typed messages that still have no destination, and the ids the
    session has been told of. Only what was typed in the session is quoted. For a session that was
    told of some, only its other messages are listed; otherwise the rest of the record's count."""
    fresh, others = awaiting(ledgers, words=words)
    mine = [word for word in fresh if word.get("session") == session]
    if told is None:
        others += len(fresh) - len(mine)
    else:
        before = set(told)
        mine, others = [word for word in mine if word["message_id"] not in before], 0
    rules = conventions()["destinations"]
    listed = mine[-rules["projection_limit"] :]
    others += len(mine) - len(listed)
    known = [*(told or ()), *(word["message_id"] for word in listed)]
    lines = []
    if listed:
        lines.append(
            f"Each needs one: `symphron destination set --record {name} --agent {agent} --session "
            f"{session} --message ID` with `--item ITEM` or `--none {'|'.join(rules['reasons'])}`."
        )
        lines += [
            f"- {word['message_id']} {local_minute(word.get('timestamp'))} "
            f"{_excerpt(word.get('text'), rules['excerpt_limit'])}"
            for word in listed
        ]
    if others:
        noun, verb = ("message", "has") if others == 1 else ("messages", "have")
        more = "more " if listed else ""
        lines.append(
            f"{others} {more}{noun} {verb} none: `symphron destination list --record {name}`."
        )
    return ["## No destination yet", *lines] if lines else [], known
