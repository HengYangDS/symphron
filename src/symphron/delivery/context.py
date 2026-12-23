"""What a client is told of the record it serves: the projection when a session's conversation holds
none that stands, and afterwards only what is new."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from ..extraction import context_limit, conventions
from ..record import Projection, RecordRead, changes, destinations, held_items, project, read_record
from ..record.registry import local_time
from . import session_state

# The session-start sources after which no earlier projection stands, so the projection is sent
# with a line saying that earlier ones are replaced. A `startup` session receives it with its first
# prompt; either kind of start outside every scope gets the one line naming the directory.
PROJECTED_STARTS = {
    "resume": "resumed",
    "clear": "cleared",
    "compact": "compacted",
    "fork": "forked",
}
# The events that bring the person's message of a turn: the text they carry says when it arrived.
# Hermes runs `pre_llm_call` once per user turn.
PROMPTS = frozenset({"UserPromptSubmit", "pre_llm_call"})
REPLACES = "earlier projections in the conversation are replaced by this one.\n"
LOG_NOTE_ROOM = 100  # what a client's limit keeps free for the note on a delivery not logged


def _units(text: str) -> int:
    """The length of a text as the clients count it, in UTF-16 units."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def _log(ledgers: Path, entry: dict) -> str:
    """Append one delivery to the log; the note for the agent when that fails."""
    try:
        log = os.open(ledgers / "deliveries.jsonl", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(log, "a", encoding="utf-8") as out:
            out.write(json.dumps(entry) + "\n")
    except OSError as error:
        return f"\n(symphron could not log this delivery: {error.strerror})"
    return ""


def _frame(event: str, source: str | None, now: str) -> str:
    asked = event in PROMPTS
    made = "The person's message of this turn arrived" if asked else "This projection was made"
    line = f"{made} at {local_time(now)}, this host's local time.\n"
    if source in PROJECTED_STARTS:
        return f"The session was {PROJECTED_STARTS[source]}; {REPLACES}{line}"
    return line


def _news(
    record: dict, read: RecordRead, session: str, trouble: str | None, items: dict
) -> tuple[str, str, list[str], dict]:
    """What a later prompt says of the ledgers and the messages that wait; what it says of the
    items; the lines that stand in for the items' own when these do not fit; and what the session
    holds once told. The first two are empty when nothing is new."""
    lines, gone, known, held = changes(read, items)
    said = [trouble] if trouble else []
    said += destinations.section(
        record["ledgers"],
        record["name"],
        compact=False,
        words=read.rows,
        session=session,
        others=False,
    )
    items_said = [*gone, *lines]
    if items_said:
        items_said = [
            f"## Changed in the record {record['body']}",
            "These lines replace what this conversation showed of the same items; others stand.",
            *items_said,
        ]
    return "\n".join(said), "\n".join(items_said), [*known, *gone], held


def _fitted(
    record: dict, read: RecordRead, session: str, now: str, budget: int, room: int
) -> Projection:
    """The projection within the budget and within the client's room, which the client counts in
    UTF-16 units: characters it counts twice, such as emoji, make a second fit necessary."""
    ledgers = record["ledgers"]
    budget = min(budget, room)
    while True:
        projection = project(
            record["body"],
            ledgers / "words.jsonl",
            ledgers / "questions.jsonl",
            ledgers / "readings.jsonl",
            budget=budget,
            now=now,
            name=record["name"],
            ledgers=ledgers,
            session=session,
            record=read,
        )
        over = _units(projection.text) - room
        if over <= 0 or projection.exceeded:
            return projection
        budget -= over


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
    every_turn: bool = False,
) -> tuple[str | None, Projection | None]:
    """The context for one delivery, None when there is nothing to say, and the projection it
    holds, None when it holds only what is new or the projection failed. On a prompt of a session
    that holds the projection only what is new is said, by what the session was told before; what
    it holds is written last, so a delivery that fails is made up at the next prompt. A client that
    does not keep a hook's text asks for the projection on `every_turn`. The delivery is logged,
    under the agent that reads it, so the record's own state can name the agents it reaches."""
    ledgers, body = record["ledgers"], record["body"]
    frame, asked = _frame(event, source, now), event in PROMPTS
    projection = before = None
    if asked and not every_turn:
        before = session_state.held(home, agent, session, record["name"])
    try:
        ledgers.mkdir(parents=True, exist_ok=True)
        read = read_record(
            body,
            ledgers / "words.jsonl",
            ledgers / "questions.jsonl",
            ledgers / "readings.jsonl",
            cwd=cwd,
            prompt=prompt,
        )
        budget = record["budget"] or conventions()["projection"]["budget"]
        limit = context_limit(agent)
        most = limit - LOG_NOTE_ROOM if limit else sys.maxsize
        held = held_items(read)
        trouble, unread = session_state.trouble(record, session, before or {})
        news, names, fits = "", [], False
        if before is not None:
            waiting, changed, names, held = _news(record, read, session, trouble, before["items"])
            news = "\n".join(filter(None, (waiting, changed)))
            # the budget is the items'; the rest is short and has nothing to fall back on
            fits = _units(changed) <= budget and _units(news) <= most - _units(frame)
        if not fits:
            head = [frame, session_state.status_line(record, session), "\n"]
            head += [REPLACES.capitalize()] if asked and not every_turn else []
            head += [f"{line}\n" for line in names]
            top = "".join(head)
            projection = _fitted(record, read, session, now, budget, most - _units(top))
            frame = top
            news = projection.text
    except Exception as error:  # shown to the agent in place of the projection
        return (
            f"{frame}symphron: the projection failed ({type(error).__name__}: {error}); "
            f"read the record body at {body} before acting."
        ), None
    context = None
    if news:
        context = frame + news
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
    if not every_turn:
        kept = {"record": record["name"], "items": held, "unread": unread}
        session_state.hold(home, agent, session, kept | ({"prompt": now} if asked else {}))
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
) -> dict | None:
    """The Claude Code or Codex hook output for one delivery, or None when nothing is new."""
    context, projection = context_of(
        home, record, agent, event, source, session, now, cwd=cwd, prompt=prompt
    )
    if context is None:
        return None
    output = {"hookSpecificOutput": {"hookEventName": event, "additionalContext": context}}
    if projection and (projection.shortened or projection.cut or projection.exceeded):
        output["systemMessage"] = (
            f"symphron: {projection.shortened} items shortened to their quotes, "
            f"{projection.cut} items cut{', over budget' if projection.exceeded else ''}; "
            f"the body is {record['body']}."
        )
    return output
