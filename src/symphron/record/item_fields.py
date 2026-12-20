"""Field, identifier and writer validation for the item commands: labels that read back from the
body, values without line breaks, and the writer's identity."""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

from .items import HEADER, ItemFault
from .record import conventions


def writer(agent: str | None, session: str | None) -> dict:
    if (agent is None) != (session is None):
        raise ItemFault("give both --agent and --session, or neither")
    if agent is None:
        return {"person": True}
    if not agent.strip() or not re.fullmatch(r"[A-Za-z0-9._-]+", session):
        raise ItemFault(f"a writer needs an agent and a session id (found {agent!r}, {session!r})")
    return {"agent": agent, "session": session}


def _check_label(label: str) -> None:
    """A field label must read back unchanged from the body the parser reads."""
    from .view import BodyFault, parse_body

    rules = conventions()["body"]
    sample = (
        f"{HEADER}\n\n### G-1 · {rules['levels'][0]} · {rules['states'][0]}\n\n- {label}: probe\n"
    )
    try:
        parsed = parse_body(sample)
    except BodyFault:
        parsed = []
    if len(parsed) != 1 or parsed[0].fields != {label: "probe"}:
        raise ItemFault(f"a field label must read back unchanged in the body: {label!r}")


def parse_fields(pairs: Iterable[str]) -> dict[str, str]:
    rules = conventions()["body"]
    out: dict[str, str] = {}
    for pair in pairs:
        if "=" not in pair:
            raise ItemFault(f"a field is given as LABEL=VALUE (found {pair!r})")
        label, value = pair.split("=", 1)
        label, value = label.strip(), value.strip()
        if not label or any(ch in label for ch in ":\n\r("):
            raise ItemFault(
                f"a field label cannot be empty or hold ':', '(' or a line break: {label!r}"
            )
        if label == rules["reading_label"]:
            raise ItemFault("set a reading with `item read --text` or `item add --reading`")
        if label == rules.get("applies_label"):
            raise ItemFault(
                "set where an item applies with `item add --applies` or `item change --applies`"
            )
        if label == "State":
            raise ItemFault("set a state with `item state --state`")
        if label in out:
            raise ItemFault(f"field {label} is given twice")
        if not value:
            raise ItemFault(f"field {label} has an empty value")
        if "\n" in value or "\r" in value:
            raise ItemFault(f"field {label} holds a line break")
        _check_label(label)
        out[label] = value
    return out


def _check_id(ident: str) -> None:
    if not isinstance(ident, str) or not re.fullmatch(conventions()["body"]["item_id"], ident):
        raise ItemFault(f"identifier {ident!r} is not of the form the markers name")


def _check_choice(value: str, kind: str, allowed: list[str]) -> None:
    if value not in allowed:
        raise ItemFault(f"{kind} {value!r} is not one the conventions know: {', '.join(allowed)}")


def _check_defects(
    ident: str, level: str, state: str, fields: dict, body_path: Path, *, check_plan: bool = True
) -> None:
    from .view import Item, body_defects

    rules = conventions()["body"]
    if state not in rules["projected_states"]:
        return
    found = body_defects(
        [Item(ident, level, state, 0, fields=dict(fields))], body_path, check_plan=check_plan
    )
    if found:
        raise ItemFault("; ".join(found))


def _reading_text(text: object, missing: str = "a reading cannot be empty") -> str:
    if not isinstance(text, str):
        raise ItemFault(missing)
    if "\n" in text or "\r" in text:
        raise ItemFault("a reading cannot hold a line break")
    text = text.strip()
    if not text:
        raise ItemFault(missing)
    return text
