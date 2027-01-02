"""One serving decision and one update pipeline behind the three agents' hooks: which record
serves a session and where it works, how each agent's own record of a turn is read from where the
last update stopped, and how an update's outcome is kept in the session's status."""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

from ..extraction import (
    Cursor,
    QuestionLog,
    UnknownFormat,
    claude_code_record_beside,
    claude_code_started_by_client,
    companion,
    conventions,
    hermes_chat,
    hermes_directory,
    read_claude_code,
    read_codex,
    read_hermes,
    still_there,
)
from ..record import Unfinished, destinations, store_questions, store_words
from ..record.config import ConfigFault, outside, records, serving
from . import session_state


def update_limit() -> float:
    """How long one update may run: the hook's timeout less the allowance for starting."""
    rules = conventions()["hook"]
    return rules["timeout_seconds"] - rules["allowance_seconds"]


def _read_deadline(deadline: float) -> float:
    """The deadline of one read in an update that ends at `deadline`: half the time left, so what
    the read finds can still be stored before the update's limit."""
    now = time.monotonic()
    return now + max(deadline - now, 0) / 2


@dataclass(frozen=True)
class Served:
    """One serving decision for a session: the records the configuration declares, the one in
    force that serves the session (None when none does), the directory it works in, the fault
    that keeps either from being known, the line a start outside every scope states, and whether
    the session has no directory at all (one served by a private chat)."""

    declared: list[dict]
    record: dict | None
    cwd: str | None
    fault: str | None = None
    outside_note: str | None = None
    no_directory: bool = False


def served(
    home: Path,
    session: str,
    day: date,
    cwd=None,
    conversation: str | None = None,
) -> Served:
    """The one serving decision: the records the configuration declares, the one that serves this
    session, and the fault that stops either from being known. The hook never raises for any of
    them, and it never guesses. A conversation id the client handed to a hook process it started
    names the session only when no record names the conversation for another session."""
    cwd = cwd if isinstance(cwd, str) and cwd else None
    try:
        declared = records(home, day)
        if (
            conversation is not None
            and any(
                conversation in record["conversations"]
                and session not in record["sessions"]
                and record.in_force(day)
                for record in declared
            )
            and claude_code_started_by_client()
        ):
            conversation = None
        record = serving(declared, session, cwd, day, conversation)
    except ConfigFault as fault:
        return Served([], None, cwd, fault=str(fault))
    return Served(declared, record, cwd, outside_note=outside(declared, cwd))


def hermes_served(home: Path, session: str, day: date, store: Path, stated=None) -> Served:
    """Hermes's serving decision. Its payload names the directory of the process that runs every
    conversation's hooks, so the directory is the store's; a conversation held in a named private
    chat is served by that chat, and has no directory."""
    first = served(home, session, day)
    scoped = any(each["scope"] or each["chats"] for each in first.declared if each.in_force(day))
    if first.record is None and not scoped:
        return first
    try:
        # the payload names the directory of the process that runs every conversation's hooks
        cwd = hermes_directory(store, session, stated)
    except sqlite3.Error, UnknownFormat:
        if first.record is None:
            raise  # a scope may hold the conversation, and nothing tells
        cwd = None
    found = served(home, session, day, cwd)
    if found.record is not None or found.fault is not None or cwd is not None:
        return found
    chat = hermes_chat(store, session)
    record = next(
        (each for each in found.declared if each.in_force(day) and chat in each["chats"]),
        None,
    )
    return replace(found, record=record, no_directory=True) if record is not None else found


@dataclass(frozen=True)
class ClaudeCodeSource:
    """An update over the Claude Code session records the record serves: this turn's own first,
    then the others it has read before whose files have grown, then the sessions it names and has
    not read yet, found beside this one. A record that names sessions continues only those; one
    that names none leaves those in `elsewhere`, which other records in force name, to them. Each
    is read from where the last update stopped, for at most half the time left, and its cursor
    moves only once what was read is stored. A record that cannot be read is named in `faults` and
    the others are still read. The status counts in `behind` the bytes not yet stored, lists in
    `missing` the named sessions whose record is not there, and counts in `waiting` the agent
    records whose control calls have no result yet."""

    transcript: Path
    elsewhere: frozenset[str]

    def update(self, record: dict, session: str, deadline: float) -> dict:
        ledgers = record["ledgers"]

        def held(cursor: Cursor | None) -> int:
            """The control questions of the agent records whose calls have no result yet."""
            if not cursor:
                return 0
            return sum(
                sum(
                    1
                    for item in record.get("items") or []
                    if isinstance(item, dict)
                    and item.get("kind") == "question"
                    and item.get("call_id") in (record.get("awaits") or ())
                )
                for record in cursor.state.get("held") or []
                if isinstance(record, dict)
            )

        def one(file: Path, cursor: Cursor | None, deadline: float) -> tuple[int, int]:
            """Continue one session record; the bytes it leaves and the records it holds."""
            size = file.stat().st_size
            if (
                cursor is not None
                and cursor.offset == size
                and not cursor.replay
                and not cursor.stored[0]
                and still_there(file, cursor, size)
            ):
                return 0, held(cursor)  # unchanged since it was read
            if deadline <= time.monotonic():
                if (
                    cursor
                    and cursor.replay
                    and cursor.progress <= size
                    and still_there(file, cursor, size)
                ):
                    start = cursor.progress
                elif cursor and cursor.offset <= size and still_there(file, cursor, size):
                    start = cursor.offset
                else:
                    start = 0
                return size - start, held(cursor)
            if cursor is None:
                # the client may kill this hook while it reads; a cursor at the start leaves the
                # record for the next update of the record to read, and claims nothing stored
                session_state.write_json(
                    ledgers.cursor(file), {"path": str(file)} | Cursor().as_dict()
                )
            seen_path = ledgers.cursor(file).with_suffix(".seen")
            found = read_claude_code(
                file, cursor, deadline=_read_deadline(deadline), seen_path=seen_path
            )
            if found.unreadable_lines:
                raise UnknownFormat(f"{found.unreadable_lines} lines are not readable JSON")
            try:
                if found.messages:
                    store_words(ledgers.words, found.messages, deadline=deadline)
                if found.questions:
                    store_questions(
                        ledgers.questions,
                        QuestionLog(questions=found.questions),
                        deadline=deadline,
                    )
            except Unfinished:
                return size - found.began, held(cursor)  # the cursor stays; the next update rereads
            if found.seen_added:
                seen_path.parent.mkdir(parents=True, exist_ok=True)
                with open(seen_path, "a", encoding="utf-8") as handle:
                    for key, mark in found.seen_added.items():
                        handle.write(f"{key} {mark}\n")
            session_state.write_json(
                ledgers.cursor(file), {"path": str(file)} | found.cursor.as_dict()
            )
            return found.remaining, held(found.cursor)

        cursors = ledgers.cursors()
        names, read_before = record["sessions"], {file.stem: file for file in cursors}
        named = {}
        for name in names:
            beside = claude_code_record_beside(self.transcript, name)
            named[beside if beside.exists() else read_before.get(name, beside)] = name
        continued = [
            file
            for file in cursors
            if (file.stem in names if names else file.stem not in self.elsewhere)
        ]
        behind, waiting, missing, faults = 0, 0, [], []
        for file in dict.fromkeys([self.transcript, *continued, *named]):
            try:
                left, holding = one(file, cursors.get(file), deadline)
            except FileNotFoundError:
                if file == self.transcript:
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


@dataclass(frozen=True)
class CodexSource:
    """An update over this turn's Codex log, read from where the last update stopped. The place
    moves only once what was read is stored, so a turn that stores nothing yet leaves the next
    update reading the same bytes. A questioned answer arrives as a message of its own, so there
    is no separate question log."""

    transcript: Path

    def update(self, record: dict, session: str, deadline: float) -> dict:
        ledgers = record["ledgers"]
        where = ledgers.place("codex", self.transcript)
        history = where.with_suffix(".history")
        found = read_codex(
            self.transcript,
            session_state.place(where),
            deadline=_read_deadline(deadline),
            history_path=history,
        )
        if found.unreadable_lines:
            raise UnknownFormat(
                f"{found.unreadable_lines} lines of the Codex transcript are not readable JSON"
            )
        if found.messages:
            store_words(ledgers.words, found.messages, deadline=deadline)
        companion.append_history(history, found.history_added)
        session_state.write_json(where, {"path": str(self.transcript)} | found.place)
        return {"behind": found.remaining}


@dataclass(frozen=True)
class HermesSource:
    """An update over this session's rows of the Hermes store, read from where the last update of
    it stopped. Hermes carries the question with each control answer, so there is no separate
    question log."""

    store: Path

    def update(self, record: dict, session: str, deadline: float) -> dict:
        ledgers = record["ledgers"]
        where = ledgers.place("hermes", self.store, session)
        history = where.with_suffix(".history")
        found = read_hermes(
            self.store,
            session,
            session_state.place(where),
            deadline=_read_deadline(deadline),
            history_path=history,
        )
        if found.unreadable_lines:
            raise UnknownFormat(
                f"{found.unreadable_lines} rows of the Hermes store are not readable"
            )
        try:
            if found.messages:
                store_words(ledgers.words, found.messages, deadline=deadline)
        except Unfinished as stop:
            raise Unfinished(stop.stored, stop.left, found.remaining) from None
        companion.append_history(history, found.history_added)
        session_state.write_json(where, {"path": str(self.store)} | found.place)
        return {"behind_rows": found.remaining}


def update_session(
    record: dict, session: str, now: str, source, *, deadline: float | None = None
) -> None:
    """Run one update of the ledgers through `source` and keep its outcome in the session's
    status. The status says `running` first, so an update the agent stops shows as unfinished. The
    destinations mark is written before the update so this turn's words count as new, and the
    acknowledgement rule runs after it; `source.update` is given the update's deadline (a
    `time.monotonic()` value), stores what it reads, and returns what the status adds; the `faults`
    it returns, or a failure it raises, make the update a failure."""
    status_path = record["ledgers"].status(session)
    try:
        session_state.write_json(status_path, {"state": "running", "started_at": now})
    except OSError:
        # nothing can be written beside the ledgers; the next projection fails on the same folder
        # and says so
        return
    try:
        destinations.mark(record["ledgers"])
        found = source.update(
            record,
            session,
            time.monotonic() + update_limit() if deadline is None else deadline,
        )
        try:
            destinations.applied(record["ledgers"], now)
        except Exception as error:
            status = {
                "state": "failed",
                "failed_at": now,
                "error": f"{type(error).__name__}: {error}"[:300],
            } | found
        else:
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
                f"stopped at the {update_limit()} s limit with {stop.left} messages not yet "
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
