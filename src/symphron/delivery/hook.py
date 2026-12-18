"""The hook entry: at the end of each turn it updates the ledgers from the session's own record;
on each prompt, and when a session is resumed or compacted, it puts the record's projection in
front of the model. It acts only for sessions a record in the person's configuration lists, until
that record's end date. It never blocks a turn, and a failure is shown, never hidden: a
configuration that cannot be used is named to the person; a failed or unfinished update is stated
in the next projection of that session; a failed projection is replaced by a line naming the
failure and the body."""

from __future__ import annotations

import json
import os
import time
from datetime import UTC, date, datetime
from pathlib import Path

from ..extraction import (
    Cursor,
    QuestionLog,
    UnknownFormat,
    claude_code_conversation,
    claude_code_record_beside,
    claude_code_started_by_client,
    conventions,
    read_claude_code,
    read_codex,
    read_hermes,
    still_there,
    store_questions,
)
from ..record import Unfinished, entries, project, store_words
from ..record.config import NAME, ConfigFault, outside, records, serving
from ..record.registry import STAMP, local_time
from . import session_state
from .judge import Ledgers, propose

# The session-start sources that follow words already in the conversation, so the projection is
# sent with a line saying earlier projections are replaced. A `startup` session holds none, and its
# first prompt receives the projection; either kind of start outside every scope gets the one line
# naming the directory.
PROJECTED_STARTS = {"resume": "resumed", "compact": "compacted", "fork": "forked"}
CLAUDE_PROJECTS = "UserPromptSubmit"
HERMES_PROJECTS, HERMES_UPDATES = "pre_llm_call", "post_llm_call"
CODEX_START, CODEX_PROJECTS, CODEX_UPDATES = "SessionStart", "UserPromptSubmit", "Stop"
# The events that bring the person's message of a turn: the projection they carry says when it
# arrived. Hermes runs `pre_llm_call` once per user turn.
PROMPTS = frozenset({CLAUDE_PROJECTS, CODEX_PROJECTS, HERMES_PROJECTS})


def _update_limit() -> float:
    rules = conventions()["hook"]
    return rules["timeout_seconds"] - rules["allowance_seconds"]


def _read_deadline(deadline: float) -> float:
    """The deadline of one read in an update that ends at `deadline`: half the time left, so what
    the read finds can still be stored before the update's limit."""
    now = time.monotonic()
    return now + max(deadline - now, 0) / 2


def _now() -> str:
    return datetime.now(UTC).strftime(STAMP)


def _hermes_work(record: dict, session: str, store: Path):
    """An update over this session's rows of the Hermes store, read from where the last update of
    it stopped. Hermes carries the question with each control answer, so there is no separate
    question log."""

    def work(deadline: float) -> dict:
        where = session_state.place_path(record["ledgers"], "hermes", store, session)
        found = read_hermes(
            store, session, session_state.place(where), deadline=_read_deadline(deadline)
        )
        if found.unreadable_lines:
            raise UnknownFormat(
                f"{found.unreadable_lines} rows of the Hermes store are not readable"
            )
        try:
            if found.messages:
                store_words(record["ledgers"] / "words.jsonl", found.messages, deadline=deadline)
        except Unfinished as stop:
            raise Unfinished(stop.stored, stop.left, found.remaining + stop.left) from None
        session_state.write_json(where, {"path": str(store)} | found.place)
        return {"behind_rows": found.remaining}

    return work


def _codex_work(record: dict, transcript: Path):
    """An update over this turn's Codex log, read from where the last update stopped. The place
    moves only once what was read is stored, so a turn that stores nothing yet leaves the next
    update reading the same bytes. A questioned answer arrives as a message of its own, so there
    is no separate question log."""

    def work(deadline: float) -> dict:
        where = session_state.place_path(record["ledgers"], "codex", transcript)
        found = read_codex(
            transcript, session_state.place(where), deadline=_read_deadline(deadline)
        )
        if found.unreadable_lines:
            raise UnknownFormat(
                f"{found.unreadable_lines} lines of the Codex transcript are not readable JSON"
            )
        if found.messages:
            store_words(record["ledgers"] / "words.jsonl", found.messages, deadline=deadline)
        session_state.write_json(where, {"path": str(transcript)} | found.place)
        return {"behind": found.remaining}

    return work


def _update(
    record: dict, session: str, now: str, work, *, deadline: float | None = None, after=None
) -> None:
    """Run one update of the ledgers and keep its outcome in the session's status. The status says
    `running` first, so an update the agent stops shows as unfinished. `work` is given the
    update's deadline (a `time.monotonic()` value), stores what it reads, and returns what the
    status adds; the `faults` it returns, or a failure it raises, make the update a failure.
    `after`, when given, is called with the messages the update stored and the ledgers it stored
    to (`Ledgers`), and what it returns joins the same status write as the outcome."""
    status_path = session_state.status_path(record, session)
    try:
        session_state.write_json(status_path, {"state": "running", "started_at": now})
    except OSError:
        # nothing can be written beside the ledgers; the next projection fails on the same folder
        # and says so
        return
    try:
        found = work(time.monotonic() + _update_limit() if deadline is None else deadline)
        fresh, read = found.pop("fresh", None), found.pop("read", Ledgers())
        faults = found.pop("faults", None)
        status = (
            {"state": "failed", "failed_at": now, "error": "; ".join(faults)[:1200]}
            if faults
            else {"state": "done", "updated_at": now}
        ) | found
        if after is not None and isinstance(fresh, list):
            status |= after(fresh, read) or {}
    except Unfinished as stop:
        status = {
            "state": "failed",
            "failed_at": now,
            "error": (
                f"stopped at the {_update_limit()} s limit with {stop.left} messages not yet "
                f"stored ({stop.stored} stored); the next turn's end continues"
            ),
        }
        if getattr(stop, "behind_rows", None) is not None:
            status["behind_rows"] = stop.behind_rows
    except (
        Exception
    ) as error:  # the hook must not block the turn; the failure is shown in the next projection
        status = {
            "state": "failed",
            "failed_at": now,
            "error": f"{type(error).__name__}: {error}"[:300],
        }
    try:
        session_state.write_json(status_path, status)
    except OSError:
        pass  # the status still says `running`, which the next projection reports as unfinished


def _claude_code_work(record: dict, transcript: Path):
    """An update over the Claude Code session records the record serves: this turn's own first,
    then the others it has read before whose files have grown, then the sessions it names and has
    not read yet, found beside this one. A record that names sessions continues only those. Each is
    read from where the last update stopped, for at most half the time left, and its cursor moves
    only once what was read is stored. A record that cannot be read is named in `faults` and the
    others are still read. The status counts in `behind` the bytes not yet stored, lists in
    `missing` the named sessions whose record is not there, and counts in `waiting` the agent
    records whose control calls have no result yet, and in `read` the words and question ledgers
    as this update's last store to each left them."""
    ledgers, stored = record["ledgers"], {}

    def held(cursor: Cursor | None) -> int:
        return len(cursor.questions.get("held") or []) if cursor else 0

    def one(file: Path, cursor: Cursor | None, deadline: float, fresh: list) -> tuple[int, int]:
        """Continue one session record; the bytes it leaves and the records it holds. The
        messages `store_words` stored, in the order they came, are appended to `fresh`."""
        size = file.stat().st_size
        if cursor is not None and cursor.offset == size and still_there(file, cursor, size):
            return 0, held(cursor)  # unchanged since it was read
        if deadline <= time.monotonic():
            return size - (cursor.offset if cursor and cursor.offset <= size else 0), held(cursor)
        found = read_claude_code(file, cursor, deadline=_read_deadline(deadline))
        if found.unreadable_lines:
            raise UnknownFormat(f"{found.unreadable_lines} lines are not readable JSON")
        try:
            if found.questions:
                *_, stored["questions"] = store_questions(
                    ledgers / "questions.jsonl",
                    QuestionLog(questions=found.questions),
                    deadline=deadline,
                    with_entries=True,
                )
            if found.messages:
                # what is stored is everything the read found: a message already in the ledger
                # costs nothing to store again, and the judge wants the turn's last one
                *_, stored["words"] = store_words(
                    ledgers / "words.jsonl", found.messages, deadline=deadline, with_entries=True
                )
                fresh.extend(found.messages)
        except Unfinished:
            return size - found.began, held(cursor)  # the cursor stays; the next update rereads
        session_state.write_json(
            session_state.cursor_path(ledgers, file), {"path": str(file)} | found.cursor.as_dict()
        )
        return found.remaining, held(found.cursor)

    def work(deadline: float) -> dict:
        cursors = session_state.cursors(ledgers)
        names, read_before = record["sessions"], {file.stem: file for file in cursors}
        named = {}
        for session in names:
            beside = claude_code_record_beside(transcript, session)
            named[beside if beside.exists() else read_before.get(session, beside)] = session
        continued = [file for file in cursors if not names or file.stem in names]
        behind, waiting, missing, faults, fresh = 0, 0, [], [], []
        for file in dict.fromkeys([transcript, *continued, *named]):
            try:
                left, holding = one(file, cursors.get(file), deadline, fresh)
            except FileNotFoundError:
                if file == transcript:
                    faults.append(f"{file}: the session's record is not there")
                elif file in named:
                    missing.append(named[file])
                continue
            except Exception as error:  # named in the status; the other records are still read
                faults.append(f"{file}: {type(error).__name__}: {error}"[:400])
                continue
            behind, waiting = behind + left, waiting + holding
        found = {"behind": behind, "missing": missing, "waiting": waiting}
        return (
            found
            | ({"faults": faults} if faults else {})
            | {"fresh": fresh, "read": Ledgers(**stored)}
        )

    return work


def _context(record: dict, agent: str, event: str, source: str | None, session: str, now: str):
    """The projection's context for one delivery, and the projection (None when it failed); the
    delivery is logged as it is made, under the agent that reads it, so the record's own state can
    name the agents it reaches."""
    ledgers, body = record["ledgers"], record["body"]
    projection = None
    try:
        ledgers.mkdir(parents=True, exist_ok=True)
        words = list(entries(ledgers / "words.jsonl"))
        projection = project(
            body,
            ledgers / "words.jsonl",
            ledgers / "questions.jsonl",
            ledgers / "readings.jsonl",
            budget=record["budget"],
            now=now,
            words=words,
        )
        from . import review as review_module

        try:
            cards = review_module.accepted_waiting(record, words=words)
            waiting = review_module.waiting_line(len(cards))
        except Exception as error:  # shown, as this module's other failures are
            waiting = (
                f"Accepted cards cannot be checked ({type(error).__name__}: {error}); "
                "the reviews ledger may need repair."
            )
        status = session_state.status_line(record, session) + (f"\n{waiting}" if waiting else "")
        context = f"{status}\n{projection.text}"
    except Exception as error:  # shown to the agent in place of the projection
        projection = None
        context = (
            f"symphron: the projection failed ({type(error).__name__}: {error}); "
            f"read the record body at {body} before acting."
        )
    made = (
        "The person's message of this turn arrived"
        if event in PROMPTS
        else "This projection was made"
    )
    context = f"{made} at {local_time(now)}, this host's local time.\n{context}"
    if source in PROJECTED_STARTS:
        context = (
            f"The session was {PROJECTED_STARTS[source]}; earlier projections in the conversation "
            f"are replaced by this one.\n{context}"
        )
    if projection is not None:
        entry = {
            "at": now,
            "event": event,
            "agent": agent,
            "source": source,
            "session": session,
            "chars": len(context),
            "shortened": projection.shortened,
            "cut": projection.cut,
            "exceeded": projection.exceeded,
        }
        try:
            log = os.open(
                ledgers / "deliveries.jsonl", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600
            )
            with os.fdopen(log, "a", encoding="utf-8") as log:
                log.write(json.dumps(entry) + "\n")
        except OSError as error:
            context += f"\n(symphron could not log this delivery: {error})"
    return context, projection


def _deliver(
    record: dict, agent: str, event: str, source: str | None, session: str, now: str
) -> dict:
    """The Claude Code hook output for one delivery."""
    context, projection = _context(record, agent, event, source, session, now)
    output = {"hookSpecificOutput": {"hookEventName": event, "additionalContext": context}}
    if projection and (projection.shortened or projection.cut or projection.exceeded):
        output["systemMessage"] = (
            f"symphron: {projection.shortened} items shortened to their quotes, "
            f"{projection.cut} items cut{', over budget' if projection.exceeded else ''}; "
            f"the body is {record['body']}."
        )
    return output


def _served(
    home: Path, session: str, cwd, day: date, conversation: str | None = None
) -> tuple[list[dict], dict | None, str | None]:
    """The records in force, the one that serves this session, and the fault that stops either
    from being known: the file cannot be read, a record is declared badly, or two records serve
    this one session. The hook never raises for any of them, and it never guesses."""
    try:
        declared = records(home, day)
        if (
            conversation is not None
            and any(
                conversation in record["conversations"]
                and session not in record["sessions"]
                and record["until"] >= day
                for record in declared
            )
            and claude_code_started_by_client()
        ):
            conversation = None
        return declared, serving(declared, session, cwd, day, conversation), None
    except ConfigFault as fault:
        return [], None, str(fault)


def handle(
    payload: dict, home: Path, *, today: str | None = None, now: str | None = None
) -> dict | None:
    """The hook's output for one Claude Code payload, or None when there is nothing to say."""
    if not isinstance(payload, dict):
        return None
    event, session = payload.get("hook_event_name"), payload.get("session_id")
    if not (isinstance(event, str) and isinstance(session, str) and NAME.fullmatch(session)):
        return None
    source = payload.get("source") if isinstance(payload.get("source"), str) else None
    projects = event == CLAUDE_PROJECTS or (event == "SessionStart" and source in PROJECTED_STARTS)
    day = date.fromisoformat(today) if today else date.today()
    conversation = claude_code_conversation()
    conversation = conversation if conversation and NAME.fullmatch(conversation) else None
    declared, record, fault = _served(home, session, payload.get("cwd"), day, conversation)
    if fault is not None:
        return (
            {
                "systemMessage": (
                    f"symphron: {home / 'config.toml'} cannot be used: {fault}. "
                    "No record is projected until it is fixed."
                )
            }
            if projects or event == "SessionStart"
            else None
        )
    if record is None:
        line = outside(declared, payload.get("cwd")) if event == "SessionStart" else None
        return {"systemMessage": line} if line else None
    now = now or _now()
    if event == "Stop":
        transcript = payload.get("transcript_path")
        if isinstance(transcript, str):
            update_deadline = time.monotonic() + _update_limit()

            def judge(fresh: list, read: Ledgers) -> dict | None:
                """Judge the session's latest own or control message in the words ledger, whether
                or not this update stored it; a proposal that cannot be stored joins the update's
                status."""
                # the judge shares what is left of the update's own budget; whatever it raises
                # is the proposal's failure, not the update's, whose ledgers are already stored
                try:
                    failure = propose(
                        home, record, session, Path(transcript), update_deadline, now, read
                    )
                except Exception as error:
                    failure = f"{type(error).__name__}: {error}"[:300]
                return {"proposal_failed_at": now, "proposal_error": failure} if failure else None

            _update(
                record,
                session,
                now,
                _claude_code_work(record, Path(transcript)),
                deadline=update_deadline,
                after=judge,
            )
        return None
    if projects:
        return _deliver(record, "claude-code", event, source, session, now)
    return None


def _hermes_store() -> Path:
    """The session store this host's Hermes writes."""
    return Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes") / "state.db"


def handle_hermes(
    payload: dict,
    home: Path,
    *,
    store: Path | None = None,
    today: str | None = None,
    now: str | None = None,
) -> dict | None:
    """The hook's output for one Hermes shell-hook payload, or None when there is nothing to say.
    Hermes reads `context` from the output of `pre_llm_call` and ignores the output of
    `post_llm_call`, where the turn's update runs."""
    if not isinstance(payload, dict):
        return None
    event, session = payload.get("hook_event_name"), payload.get("session_id")
    if not (
        isinstance(event, str)
        and event in (HERMES_PROJECTS, HERMES_UPDATES)
        and isinstance(session, str)
        and NAME.fullmatch(session)
    ):
        return None
    projects = event == HERMES_PROJECTS
    day = date.fromisoformat(today) if today else date.today()
    declared, record, fault = _served(home, session, payload.get("cwd"), day)
    if fault is not None:
        return (
            {
                "context": (
                    f"symphron: {home / 'config.toml'} cannot be used: {fault}. "
                    "No record is projected until it is fixed."
                )
            }
            if projects
            else None
        )
    if record is None:
        # Hermes has no session-start event: its first `pre_llm_call` is the session's start, and
        # `extra.is_first_turn` is how the client states that this is it.
        extra = payload.get("extra")
        first = isinstance(extra, dict) and extra.get("is_first_turn") is True
        line = outside(declared, payload.get("cwd")) if projects and first else None
        return {"context": line} if line else None
    now = now or _now()
    if event == HERMES_UPDATES:
        _update(record, session, now, _hermes_work(record, session, store or _hermes_store()))
        return None
    context, _ = _context(record, "hermes", event, None, session, now)
    return {"context": context}


def handle_codex(
    payload: dict, home: Path, *, today: str | None = None, now: str | None = None
) -> dict | None:
    """The hook's output for one Codex payload, or None when there is nothing to say. Codex reads
    `hookSpecificOutput.additionalContext` from `SessionStart` and `UserPromptSubmit`, and treats an
    empty output from `Stop` as success, where the turn's update runs."""
    if not isinstance(payload, dict):
        return None
    event, session = payload.get("hook_event_name"), payload.get("session_id")
    if not (
        isinstance(event, str)
        and event in (CODEX_START, CODEX_PROJECTS, CODEX_UPDATES)
        and isinstance(session, str)
        and NAME.fullmatch(session)
    ):
        return None
    source = payload.get("source") if isinstance(payload.get("source"), str) else None
    projects = event == CODEX_PROJECTS or (event == CODEX_START and source in PROJECTED_STARTS)
    day = date.fromisoformat(today) if today else date.today()
    declared, record, fault = _served(home, session, payload.get("cwd"), day)
    if fault is not None:
        return (
            {
                "systemMessage": (
                    f"symphron: {home / 'config.toml'} cannot be used: {fault}. "
                    "No record is projected until it is fixed."
                )
            }
            if projects or event == CODEX_START
            else None
        )
    if record is None:
        line = outside(declared, payload.get("cwd")) if event == CODEX_START else None
        return {"systemMessage": line} if line else None
    now = now or _now()
    if event == CODEX_UPDATES:
        transcript = payload.get("transcript_path")
        if isinstance(transcript, str):
            _update(record, session, now, _codex_work(record, Path(transcript)))
        return None
    if projects:
        return _deliver(record, "codex", event, source, session, now)
    return None
