"""What a client is told of the record it serves: the projection when a session's conversation holds
none that stands, and afterwards only what is new."""

from __future__ import annotations

import json
import os
from pathlib import Path

from .. import reading
from ..extraction import context_limit, conventions
from ..record import changes, entries, project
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
LOG_NOTE_ROOM = 100  # what a client's limit keeps free for the note on a delivery not logged


def _units(text: str) -> int:
    """The length of a text as the clients count it, in UTF-16 units."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def _received(ledgers: Path, agent: str, session: str) -> str | None:
    """When the session last received the record, by the delivery log; None when the log names no
    delivery to it or cannot be read, and the session then receives the projection."""
    try:
        lines = (ledgers / "deliveries.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError, UnicodeDecodeError:
        return None
    for line in reversed(lines):
        if session not in line:
            continue
        try:
            entry = reading.loads(line)
        except ValueError:
            continue
        if (
            isinstance(entry, dict)
            and (entry.get("agent"), entry.get("session")) == (agent, session)
            and isinstance(entry.get("at"), str)
        ):
            return entry["at"]
    return None


def _log(ledgers: Path, entry: dict) -> str:
    """Append one delivery to the log; the note for the agent when that fails."""
    try:
        log = os.open(ledgers / "deliveries.jsonl", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(log, "a", encoding="utf-8") as out:
            out.write(json.dumps(entry) + "\n")
    except OSError as error:
        return f"\n(symphron could not log this delivery: {error.strerror})"
    return ""


def context_of(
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
):
    """The context for one delivery, None when there is nothing to say, and the projection it
    holds, None when it holds only what is new or the projection failed. A client that does not
    keep a hook's text asks for the projection on `every_turn`. The delivery is logged as it is
    made, under the agent that reads it, so the record's own state can name the agents it reaches
    and the next prompt can tell what is new."""
    ledgers, body = record["ledgers"], record["body"]
    made = (
        "The person's message of this turn arrived"
        if event in PROMPTS
        else "This projection was made"
    )
    frame = f"{made} at {local_time(now)}, this host's local time.\n"
    if source in PROJECTED_STARTS:
        frame = (
            f"The session was {PROJECTED_STARTS[source]}; earlier projections in the conversation "
            f"are replaced by this one.\n{frame}"
        )
    here = {"cwd": cwd, "prompt": prompt}
    projection, news = None, ""
    try:
        ledgers.mkdir(parents=True, exist_ok=True)
        status = session_state.status_line(record, session)
        budget = record["budget"] or conventions()["projection"]["budget"]
        limit = context_limit(agent)
        room = limit - LOG_NOTE_ROOM - _units(f"{frame}{status}\n") if limit else budget
        budget = min(budget, room)
        words = list(entries(ledgers / "words.jsonl"))
        since = None
        if event in PROMPTS and not every_turn:
            since = _received(ledgers, agent, session)
        if since is not None:
            new = changes(
                body,
                ledgers,
                since=since,
                session=session,
                name=record["name"],
                words=words,
                **here,
            )
            news = "\n".join(filter(None, (session_state.trouble(record, session), new)))
            if not news:
                return None, None
        if since is None or _units(news) > budget:
            news = ""
            while True:
                projection = project(
                    body,
                    ledgers / "words.jsonl",
                    ledgers / "questions.jsonl",
                    ledgers / "readings.jsonl",
                    budget=budget,
                    now=now,
                    words=words,
                    name=record["name"],
                    ledgers=ledgers,
                    session=session,
                    **here,
                )
                over = _units(projection.text) - room if limit else 0
                if over <= 0 or projection.exceeded:
                    break
                budget -= over  # characters the client counts twice, such as emoji
    except Exception as error:  # shown to the agent in place of the projection
        return (
            f"{frame}symphron: the projection failed ({type(error).__name__}: {error}); "
            f"read the record body at {body} before acting."
        ), None
    context = frame + (news or f"{status}\n{projection.text}")
    entry = {
        "at": now,
        "event": event,
        "agent": agent,
        "source": source,
        "session": session,
        "kind": "changes" if news else "projection",
        "chars": len(context),
        "shortened": projection.shortened if projection else 0,
        "cut": projection.cut if projection else 0,
        "exceeded": projection.exceeded if projection else False,
    }
    return context + _log(ledgers, entry), projection


def deliver(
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
        record, agent, event, source, session, now, cwd=cwd, prompt=prompt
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
