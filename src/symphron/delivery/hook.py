"""The hook entry: at the end of each turn it updates the ledgers from the session's own record;
when a session's conversation holds no projection that stands it puts one in front of the model,
and on later prompts only what is new. It acts only for sessions a record in the person's
configuration lists, until that record's end date. It never blocks a turn, and a failure is shown,
never hidden: a configuration that cannot be used is named to the person; a failed or unfinished
update is stated at the next prompt of that session; a failed projection is replaced by a line
naming the failure and the body."""

from __future__ import annotations

import os
import sqlite3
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
    hermes_chat,
    hermes_directory,
    read_claude_code,
    read_codex,
    read_hermes,
    still_there,
    store_questions,
)
from ..record import Unfinished, destinations, store_words
from ..record.config import NAME, ConfigFault, outside, records, serving
from ..record.registry import STAMP
from . import session_state
from .context import PROJECTED_STARTS, context_of, deliver

# A turn ends well, in an error or by an interruption, and each client states each by its own event.
CLAUDE_PROJECTS, CLAUDE_UPDATES = "UserPromptSubmit", ("Stop", "StopFailure", "Interrupt")
# `on_session_end` ends every turn of Hermes, `post_llm_call` before it only one with an answer.
HERMES_PROJECTS, HERMES_UPDATES = "pre_llm_call", ("post_llm_call", "on_session_end")
CODEX_START, CODEX_PROJECTS = "SessionStart", "UserPromptSubmit"
CODEX_UPDATES = ("Stop", "Interrupt")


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


def _update(record: dict, session: str, now: str, work, *, deadline: float | None = None) -> None:
    """Run one update of the ledgers and keep its outcome in the session's status. The status says
    `running` first, so an update the agent stops shows as unfinished. The destinations mark is
    written before `work` so this turn's words count as new, and the acknowledgement rule runs
    after it; `work` is given the update's deadline (a `time.monotonic()` value), stores what it
    reads, and returns what the status adds; the `faults` it returns, or a failure it raises,
    make the update a failure."""
    status_path = session_state.status_path(record, session)
    try:
        session_state.write_json(status_path, {"state": "running", "started_at": now})
    except OSError:
        # nothing can be written beside the ledgers; the next projection fails on the same folder
        # and says so
        return
    try:
        destinations.mark(record["ledgers"])
        found = work(time.monotonic() + _update_limit() if deadline is None else deadline)
        destinations.applied(record["ledgers"], now)
        faults = found.pop("faults", None)
        status = (
            {"state": "failed", "failed_at": now, "error": "; ".join(faults)[:1200]}
            if faults
            else {"state": "done", "updated_at": now}
        ) | found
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


def _claude_code_work(record: dict, transcript: Path, elsewhere: set[str]):
    """An update over the Claude Code session records the record serves: this turn's own first,
    then the others it has read before whose files have grown, then the sessions it names and has
    not read yet, found beside this one. A record that names sessions continues only those; one
    that names none leaves those in `elsewhere`, which other records in force name, to them. Each
    is read from where the last update stopped, for at most half the time left, and its cursor
    moves only once what was read is stored. A record that cannot be read is named in `faults` and
    the others are still read. The status counts in `behind` the bytes not yet stored, lists in
    `missing` the named sessions whose record is not there, and counts in `waiting` the agent
    records whose control calls have no result yet."""
    ledgers = record["ledgers"]

    def held(cursor: Cursor | None) -> int:
        return len(cursor.questions.get("held") or []) if cursor else 0

    def one(file: Path, cursor: Cursor | None, deadline: float) -> tuple[int, int]:
        """Continue one session record; the bytes it leaves and the records it holds."""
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
                store_questions(
                    ledgers / "questions.jsonl",
                    QuestionLog(questions=found.questions),
                    deadline=deadline,
                )
            if found.messages:
                store_words(ledgers / "words.jsonl", found.messages, deadline=deadline)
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
        continued = [
            file
            for file in cursors
            if (file.stem in names if names else file.stem not in elsewhere)
        ]
        behind, waiting, missing, faults = 0, 0, [], []
        for file in dict.fromkeys([transcript, *continued, *named]):
            try:
                left, holding = one(file, cursors.get(file), deadline)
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
        return found | ({"faults": faults} if faults else {})

    return work


def _text(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _path(value: object) -> Path | None:
    return Path(value) if isinstance(value, str) else None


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
    if event == "SessionStart":
        session_state.forget(home, "claude-code", session)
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
    if event in CLAUDE_UPDATES:
        transcript = payload.get("transcript_path")
        if isinstance(transcript, str):
            update_deadline = time.monotonic() + _update_limit()
            elsewhere = {name for r in declared if r["until"] >= day for name in r["sessions"]}
            _update(
                record,
                session,
                now,
                _claude_code_work(record, Path(transcript), elsewhere),
                deadline=update_deadline,
            )
        return None
    if projects:
        prompt = payload.get("prompt") if event == CLAUDE_PROJECTS else None
        return deliver(
            home,
            record,
            "claude-code",
            event,
            source,
            session,
            now,
            cwd=_text(payload.get("cwd")),
            prompt=_text(prompt),
            transcript=_path(payload.get("transcript_path")),
        )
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
        and event in (HERMES_PROJECTS, *HERMES_UPDATES)
        and isinstance(session, str)
        and NAME.fullmatch(session)
    ):
        return None
    projects = event == HERMES_PROJECTS
    day = date.fromisoformat(today) if today else date.today()
    store = store or _hermes_store()
    declared, record, fault = _served(home, session, None, day)
    extra = payload.get("extra")
    in_force = [each for each in declared if each["until"] >= day]
    scoped, cwd = any(each["scope"] or each["chats"] for each in in_force), None
    if record is not None or scoped:
        try:
            # the payload names the directory of the process that runs every conversation's hooks
            cwd = hermes_directory(store, session, payload.get("cwd"))
        except sqlite3.Error:
            if record is None:
                raise  # a scope may hold the conversation, and nothing tells
        declared, record, fault = _served(home, session, cwd, day)
        if record is None and cwd is None and (chat := hermes_chat(store, session)):
            record = next((each for each in in_force if chat in each["chats"]), None)
            if record is not None:
                cwd, extra = "/", None  # no project holds it, and no path named in it selects one
    if fault is not None:
        return (
            {
                # the fault may name a chat or the setting, and someone else may write in this one
                "context": "symphron: its configuration cannot be used; no record is projected."
            }
            if projects
            else None
        )
    if record is None:
        # Hermes has no session-start event: its first `pre_llm_call` is the session's start, and
        # `extra.is_first_turn` is how the client states that this is it.
        first = isinstance(extra, dict) and extra.get("is_first_turn") is True
        line = outside(declared, cwd) if projects and first else None
        if projects and first and _text(cwd) is None and scoped:
            line = (
                "symphron: Hermes states no directory for this conversation, so no record that "
                "serves by directory serves it, and nothing said in it is stored."
            )
        return {"context": line} if line else None
    now = now or _now()
    if event in HERMES_UPDATES:
        _update(record, session, now, _hermes_work(record, session, store))
        return None
    context, _ = context_of(
        home,
        record,
        "hermes",
        event,
        None,
        session,
        now,
        cwd=_text(cwd),
        prompt=_text(extra.get("user_message")) if isinstance(extra, dict) else None,
        every_turn=True,  # Hermes adds a hook's text to one request and does not keep it
    )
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
        and event in (CODEX_START, CODEX_PROJECTS, *CODEX_UPDATES)
        and isinstance(session, str)
        and NAME.fullmatch(session)
    ):
        return None
    if event == CODEX_START:
        session_state.forget(home, "codex", session)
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
    if event in CODEX_UPDATES:
        transcript = payload.get("transcript_path")
        if isinstance(transcript, str):
            _update(record, session, now, _codex_work(record, Path(transcript)))
        return None
    if projects:
        prompt = payload.get("prompt") if event == CODEX_PROJECTS else None
        return deliver(
            home,
            record,
            "codex",
            event,
            source,
            session,
            now,
            cwd=_text(payload.get("cwd")),
            prompt=_text(prompt),
            transcript=_path(payload.get("transcript_path")),
        )
    return None
