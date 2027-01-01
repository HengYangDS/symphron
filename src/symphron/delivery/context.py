"""What a client is told of the record it serves: the projection when a session's conversation holds
none that stands, and afterwards only what is new."""

from __future__ import annotations

import json
import os
import sys
from functools import partial
from pathlib import Path

from ..extraction import context_limit, conventions, turn_ended
from ..record import Projection, RecordRead, changes, held_items, project, read_record
from ..record.registry import local_time
from . import session_state
from .destination_section import section
from .events import EVENTS, PROJECTED_STARTS

# The events that bring the person's message of a turn: the text they carry says when it arrived.
PROMPTS = frozenset(event for each in EVENTS.values() for event in each.prompts)
LOG_NOTE_ROOM = 100  # what a client's limit keeps free for the note on a delivery not logged


def _units(text: str) -> int:
    """The length of a text as the clients count it, in UTF-16 units."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def _log(ledgers, entry: dict) -> str:
    """Append one delivery to the log; the note for the agent when that fails."""
    try:
        log = os.open(ledgers.deliveries, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(log, "a", encoding="utf-8") as out:
            out.write(json.dumps(entry) + "\n")
    except OSError as error:
        return f"\n(symphron could not log this delivery: {error.strerror})"
    return ""


def _said(*parts: str | list[str] | None) -> str:
    """The parts that say something, one to a line."""
    return "\n".join("\n".join(p) if isinstance(p, list) else p for p in parts if p)


def _fitted(record: dict, read: RecordRead, budget: int, room: int) -> Projection:
    """The projection within the budget and within the client's room, which the client counts in
    UTF-16 units: characters it counts twice, such as emoji, make a second fit necessary."""
    budget = min(budget, room)
    while True:
        projection = project(
            record["body"],
            record["ledgers"],
            budget=budget,
            name=record["name"],
            record=read,
        )
        units = _units(projection.text)
        if units <= room or projection.exceeded or budget <= 0:
            return projection
        budget = budget * room // units


def context_of(
    home: Path,
    record: dict,
    agent: str,
    event: str,
    source: str | None,
    session: str,
    now: str,
    *,
    cwd: str | None = None,
    prompt: str | None = None,
    transcript: Path | None = None,
    every_turn: bool = False,
    no_directory: bool = False,
) -> tuple[str | None, Projection | None]:
    """The context for one delivery, None when there is nothing to say, and the projection it
    holds, None when it holds only what is new or the projection failed. On a prompt of a session
    that holds the projection only what is new is said, by what the session was told before; what
    it holds is written last, so a delivery that fails is made up at the next prompt. A client that
    does not keep a hook's text asks for the projection on `every_turn`. The delivery is logged,
    under the agent that reads it, so the record's own state can name the agents it reaches."""
    ledgers, name, asked = record["ledgers"], record["name"], event in PROMPTS
    frame = (
        f"{'This message arrived' if asked else 'Made'} {local_time(now)}, local time."
        f" Session {session}."
    )
    if source in PROJECTED_STARTS:
        frame += (
            f" The session was {PROJECTED_STARTS[source]}: this replaces every earlier projection."
        )
    told = session_state.held(home, agent, session, name, every_turn=every_turn) if asked else None
    previous = (
        session_state.held(home, agent, session, name, every_turn=True) if not asked else None
    )
    before, shown = (told.items, told.shown) if told else (None, None)
    projection = None
    try:
        ledgers.folder.mkdir(parents=True, exist_ok=True)
        read = read_record(
            record["body"], ledgers, cwd=cwd, prompt=prompt, no_directory=no_directory
        )
        budget = record["budget"] or conventions()["projection"]["budget"]
        limit = context_limit(agent)
        most = limit - LOG_NOTE_ROOM if limit else sys.maxsize
        ended = turn_ended(agent, transcript, told.prompt) if told and told.prompt else None
        trouble, unread = session_state.trouble(record, session, told, now, ended)
        unfiled = partial(
            section, ledgers, name, agent=agent, session=session, indexed=read.indexed
        )
        waiting, listed = unfiled(told=told.waiting if told else None)
        news, names, held = [], [], held_items(read)
        if before is not None:
            lines, gone, known, held = changes(read, before, shown)
            news, names = [*gone, *lines], [*known, *gone]
            if news:
                news.insert(0, f"## Changed in record {name}: this is how these items stand now")
            if shown is not None:
                named = {ident for ident, mark in held.items() if before.get(ident) != mark}
                held_in_force = {item.id for item in read.in_force}
                shown = sorted((set(shown) | named) & held_in_force)
        said = _said(trouble, waiting, news)
        # the budget is the items'; the rest is short and has nothing to fall back on
        fits = len(_said(news)) <= budget and _units(said) <= most - _units(frame) - 1
        if before is None or not fits:
            if asked and not every_turn:
                frame += " This replaces any earlier projection."
            top = _said(frame, trouble, names)
            projection = _fitted(record, read, budget, most - _units(top) - 1)
            shown = sorted(projection.shown)
            held = held_items(read)
            left = most - _units(top) - 1 - _units(projection.text) - 1
            if before is not None:
                waiting, listed = unfiled(told=None)  # the list it replaces is listed again
            if _units(_said(waiting)) > left:
                waiting, listed = [], None  # the next prompt lists them
            context = _said(top, waiting, projection.text)
        else:
            context = _said(frame, said) if said else None
    except Exception as error:  # shown to the agent in place of the projection
        if asked:
            session_state.hold(
                home,
                agent,
                session,
                session_state.Told(
                    record=name,
                    items=told.items if told else None,
                    unread=told.unread if told else "",
                    waiting=told.waiting if told else None,
                    shown=told.shown if told else None,
                    prompt=now,
                ),
            )
        return (
            f"{frame}\nsymphron: the projection failed ({type(error).__name__}: {error}); "
            f"read the record body at {record['body']} before acting."
        ), None
    if context is not None:
        entry = {
            "at": now,
            "event": event,
            "agent": agent,
            "source": source,
            "session": session,
            "kind": "projection" if projection else "changes",
            "chars": len(context),
            "shortened": projection.shortened if projection else 0,
            "cut": projection.cut if projection else 0,
            "exceeded": projection.exceeded if projection else False,
        }
        context += _log(ledgers, entry)
    kept = session_state.Told(
        record=name,
        items=held,
        unread=unread,
        waiting=listed,
        shown=shown,
        prompt=now if asked else (previous.prompt if previous else None),
    )
    session_state.hold(home, agent, session, kept)
    return context, projection


def deliver(
    home: Path,
    record: dict,
    agent: str,
    event: str,
    source: str | None,
    session: str,
    now: str,
    *,
    cwd: str | None = None,
    prompt: str | None = None,
    transcript: Path | None = None,
) -> dict | None:
    """The Claude Code or Codex hook output for one delivery, or None when nothing is new."""
    context, projection = context_of(
        home,
        record,
        agent,
        event,
        source,
        session,
        now,
        cwd=cwd,
        prompt=prompt,
        transcript=transcript,
    )
    if context is None:
        return None
    output = {"hookSpecificOutput": {"hookEventName": event, "additionalContext": context}}
    if projection and (projection.cut or projection.exceeded):
        over = ", over budget" if projection.exceeded else ""
        output["systemMessage"] = (
            f"symphron: record {record['name']} does not fit: {projection.cut} left out{over}."
        )
    return output
