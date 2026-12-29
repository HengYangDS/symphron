"""The JSON hook documents of the agents whose hooks live in a settings object: adding
Symphron's entries at the events a run writes and removing the entries a run wrote."""

from __future__ import annotations

from .faults import InstallFault
from .inspect import ENTRIES, TIMEOUT, command


def with_entries(document: dict, agent: str, events: list[str]) -> dict:
    for event in events:
        matcher = ENTRIES[agent]["events"][event]
        # An entry of this agent declared another way would run beside the one written now; the
        # declared entry replaces it at this event.
        document, _ = without_entries(document, agent, [event])
        hooks = _hooks_of(document)
        entry = {"type": "command", "command": command(agent), "timeout": TIMEOUT}
        group: dict = {"hooks": [entry]}
        if matcher:
            group = {"matcher": matcher, **group}
        hooks.setdefault(event, []).append(group)
    return document


def _hooks_of(document: dict) -> dict:
    """The document's `hooks` object, created in the document when absent."""
    if "hooks" not in document:
        document["hooks"] = {}
    hooks = document["hooks"]
    if not isinstance(hooks, dict):
        raise InstallFault("the `hooks` value is not an object")
    return hooks


def without_entries(
    document: dict,
    agent: str,
    events: list[str],
    *,
    keep_empty_hooks: bool = False,
    keep_events: tuple[str, ...] = (),
    single: bool = False,
) -> tuple[dict, bool]:
    """The document with Symphron's entries at these events removed, and whether any was removed.
    A group that held none of them keeps its entries, even an empty list or an empty hooks list.
    With `single`, only the first matching entry of each event is removed."""
    hooks = document.get("hooks")
    if not isinstance(hooks, dict):
        return document, False
    changed = False
    for event in events:
        groups = hooks.get(event)
        if not isinstance(groups, list):
            continue
        kept = []
        removed = False
        dropped = False
        for group in groups:
            if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
                kept.append(group)
                continue
            entries = group["hooks"]
            remaining = []
            for entry in entries:
                if (
                    (not single or not dropped)
                    and isinstance(entry, dict)
                    and entry.get("command") == command(agent)
                ):
                    dropped = True
                    continue
                remaining.append(entry)
            if len(remaining) == len(entries):
                kept.append(group)
            elif remaining:
                group["hooks"] = remaining
                kept.append(group)
                removed = True
            else:
                removed = True
        if removed:
            changed = True
            if kept:
                hooks[event] = kept
            elif event in keep_events:
                hooks[event] = []
            else:
                hooks.pop(event, None)
    if changed and not hooks and not keep_empty_hooks:
        document.pop("hooks", None)
    return document, changed
