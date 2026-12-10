"""The hook entry: at the end of each turn it updates the ledgers from the session's own record;
on each prompt, and when a session is resumed or compacted, it puts the record's projection in
front of the model. It acts only for sessions a record in the person's configuration lists, until
that record's end date. It never blocks a turn, and a failure is shown, never hidden: a
configuration that cannot be used is named to the person; a failed or unfinished update is stated
in the next projection of that session; a failed projection is replaced by a line naming the
failure and the body."""

from __future__ import annotations

import functools
import json
import os
import re
import time
import tomllib
from datetime import UTC, date, datetime
from importlib import resources
from pathlib import Path

from symphron import reading

from ..extraction import (
    UnknownFormat,
    extract_claude_code,
    extract_codex,
    extract_hermes,
    read_claude_code_questions,
    store_questions,
)
from ..record import Unfinished, project, store_words

PROJECTED_STARTS = {"resume": "resumed", "compact": "compacted"}
HERMES_PROJECTS, HERMES_UPDATES = "pre_llm_call", "post_llm_call"
CODEX_START, CODEX_PROJECTS, CODEX_UPDATES = "SessionStart", "UserPromptSubmit", "Stop"
PLAIN_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


class ConfigFault(Exception):
    """The person's configuration cannot be used as it is."""


@functools.cache
def _rules() -> dict:
    return tomllib.loads(
        (resources.files("symphron") / "conventions.toml").read_text(encoding="utf-8")
    )["hook"]


def _update_limit() -> float:
    return _rules()["update_seconds"]


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _absolute(value, name: str, field: str) -> Path:
    if not (isinstance(value, str) and value):
        raise ConfigFault(f"record {name!r} needs `{field}`, a path")
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise ConfigFault(
            f"record {name!r} has a `{field}` that is not an absolute path: {value!r}"
        )
    return path


def _end_date(value, name: str) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, str) and DAY.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise ConfigFault(
        f"record {name!r} needs `until`, an end date written YYYY-MM-DD (found {value!r})"
    )


def _records(home: Path, today: date) -> list[dict] | None:
    """The records of the person's configuration, checked; None when there is no configuration."""
    path = home / "config.toml"
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as error:
        raise ConfigFault(f"it cannot be read ({error})") from None
    try:
        tables = tomllib.loads(text).get("record", [])
    except tomllib.TOMLDecodeError as error:
        raise ConfigFault(f"it is not valid TOML ({error})") from None
    if not (isinstance(tables, list) and all(isinstance(t, dict) for t in tables)):
        raise ConfigFault("`record` must be a list of [[record]] tables")
    records, served, ledgers_of, scopes_of = [], {}, {}, []
    for table in tables:
        name = table.get("name")
        if not (isinstance(name, str) and PLAIN_NAME.fullmatch(name)):
            raise ConfigFault(
                "a record needs `name`, a plain name of letters, digits, '.', '_' or '-' "
                f"(found {name!r})"
            )
        if any(r["name"] == name for r in records):
            raise ConfigFault(f"two records are named {name!r}")
        sessions = table.get("sessions")
        if sessions is not None and not (
            isinstance(sessions, list)
            and all(isinstance(s, str) and PLAIN_NAME.fullmatch(s) for s in sessions)
        ):
            raise ConfigFault(
                f"record {name!r} has a `sessions` that is not a list of session ids "
                f"(found {sessions!r})"
            )
        scope = table.get("scope")
        if scope is not None and not (
            isinstance(scope, list) and scope and all(isinstance(s, str) and s for s in scope)
        ):
            raise ConfigFault(
                f"record {name!r} has a `scope` that is not a list of directories (found {scope!r})"
            )
        if not scope and not sessions:
            raise ConfigFault(
                f"record {name!r} needs `scope`, one or more absolute directories a session works "
                "in, or `sessions`, the ids it serves"
            )
        budget = table.get("budget")
        if budget is not None and not (
            isinstance(budget, int) and not isinstance(budget, bool) and budget > 0
        ):
            raise ConfigFault(
                f"record {name!r} has a `budget` that is not a positive number of characters"
            )
        record = {
            "name": name,
            "body": _absolute(table.get("body"), name, "body"),
            "scope": [_absolute(root, name, "scope") for root in scope or ()],
            "sessions": sessions or [],
            "budget": budget,
            "until": _end_date(table.get("until"), name),
            "ledgers": _absolute(table["ledgers"], name, "ledgers")
            if "ledgers" in table
            else home.absolute() / "records" / name,
        }
        shared = ledgers_of.setdefault(os.path.normpath(record["ledgers"]), name)
        if shared != name:
            raise ConfigFault(
                f"records {shared!r} and {name!r} share the ledgers {record['ledgers']}"
            )
        for root in record["scope"]:
            for other, held in scopes_of:
                for inner, outer in ((root, held), (held, root)):
                    if inner == outer or outer in inner.parents:
                        raise ConfigFault(
                            f"records {other!r} and {name!r} overlap: the scope {inner} lies "
                            f"inside {outer}"
                        )
            scopes_of.append((name, root))
        if record["until"] >= today:
            for session in record["sessions"]:
                if served.setdefault(session, name) != name:
                    raise ConfigFault(
                        f"session {session} is listed by records {served[session]!r} and "
                        f"{name!r}, both in force"
                    )
        records.append(record)
    return records


def _serving(records: list[dict] | None, session: str, cwd, day: date) -> dict | None:
    """The record that serves this session: one whose scope holds the working directory, or one
    that names the session while declaring no scope; narrowed by `sessions` when a record names
    them."""
    folder = Path(cwd).expanduser() if isinstance(cwd, str) and cwd else None
    if folder is not None:
        folder = Path(os.path.abspath(folder))
    for record in records or []:
        if record["until"] < day:
            continue
        if record["sessions"] and session not in record["sessions"]:
            continue
        if not record["scope"]:
            if session in record["sessions"]:
                return record
            continue
        if folder is not None and any(
            folder == root or root in folder.parents for root in record["scope"]
        ):
            return record
    return None


def _outside(records: list[dict] | None, payload: dict, event: str) -> str | None:
    """One line for a session started where no record reaches, when the records use scopes; a
    configuration that serves by session ids only says nothing, as it did before scopes."""
    if event != "SessionStart" or not records:
        return None
    if not any(record["scope"] for record in records):
        return None
    cwd = payload.get("cwd")
    if not (isinstance(cwd, str) and cwd):
        return None
    folder = Path(os.path.abspath(Path(cwd).expanduser()))
    return (
        f"symphron: no record covers {folder}; `symphron install --check` lists the records and "
        "the directories each is in force in."
    )


def _status_path(record: dict, session: str) -> Path:
    return record["ledgers"] / "status" / f"{session}.json"


def _write_status(path: Path, status: dict) -> None:
    """Replace a session's status in one step, so that a reader sees the old status or the new
    one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    scratch.write_text(json.dumps(status) + "\n", encoding="utf-8")
    os.replace(scratch, path)


def _claude_code_reader(transcript: Path):
    """Read the Claude Code transcript once: its words and its question log, checked together."""

    def read():
        extraction = extract_claude_code(transcript)
        log = read_claude_code_questions(transcript)
        unreadable = max(extraction.unreadable_lines, log.unreadable_lines)
        if unreadable:
            raise UnknownFormat(f"{unreadable} lines of the session record are not readable JSON")
        return extraction.messages, log

    return read


def _hermes_reader(store: Path, session: str):
    """Read the Hermes store once, keeping the words of the session this hook serves; Hermes
    carries the question with each control answer, so there is no separate question log."""

    def read():
        extraction = extract_hermes(store)
        if extraction.unreadable_lines:
            raise UnknownFormat(
                f"{extraction.unreadable_lines} rows of the Hermes store are not readable"
            )
        return [m for m in extraction.messages if m.session == session], None

    return read


def _codex_reader(transcript: Path):
    """Read the Codex rollout once; a questioned answer arrives as a message of its own, so there
    is no separate question log."""

    def read():
        extraction = extract_codex(transcript)
        if extraction.unreadable_lines:
            raise UnknownFormat(
                f"{extraction.unreadable_lines} lines of the Codex transcript are not readable JSON"
            )
        return extraction.messages, None

    return read


def _update(record: dict, session: str, now: str, *, read) -> None:
    """Store what is new in the session's record. The status says `running` first, so an update
    the agent stops shows as unfinished; questions are stored before words, so a reader never
    sees an answer without the question it answers; nothing is stored unless the whole reading of
    the record succeeds."""
    ledgers, status_path = record["ledgers"], _status_path(record, session)
    try:
        _write_status(status_path, {"state": "running", "started_at": now})
    except OSError:
        # nothing can be written beside the ledgers; the next projection fails on the same folder
        # and says so
        return
    started = time.monotonic()
    try:
        messages, questions = read()
        if questions is not None:
            store_questions(ledgers / "questions.jsonl", questions)
        store_words(ledgers / "words.jsonl", messages, deadline=started + _update_limit())
        status = {"state": "done", "updated_at": now}
    except Unfinished as stop:
        status = {
            "state": "failed",
            "failed_at": now,
            "error": (
                f"stopped at the {_update_limit()} s limit with {stop.left} messages not yet "
                f"stored ({stop.stored} stored); the next turn's end continues"
            ),
        }
    except (
        Exception
    ) as error:  # the hook must not block the turn; the failure is shown in the next projection
        status = {
            "state": "failed",
            "failed_at": now,
            "error": f"{type(error).__name__}: {error}"[:300],
        }
    try:
        _write_status(status_path, status)
    except OSError:
        pass  # the status still says `running`, which the next projection reports as unfinished


def _status_line(record: dict, session: str) -> str:
    path = _status_path(record, session)
    try:
        status = reading.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return (
            "Ledgers not updated yet for this session: quotes are checked against the words "
            "stored so far."
        )
    except (OSError, ValueError):
        status = None
    state = status.get("state") if isinstance(status, dict) else None
    if state == "done":
        return f"Ledgers updated {status.get('updated_at')}."
    if state == "failed":
        return (
            f"Ledger update failed at {status.get('failed_at')}: {status.get('error')}. "
            "Quotes are checked against the words stored before it."
        )
    if state == "running":
        return (
            f"A ledger update started at {status.get('started_at')} and has not finished "
            "(it may have been stopped); quotes are checked against the words stored before it."
        )
    return (
        f"The ledger status at {path} cannot be read; quotes are checked against the words "
        "stored so far."
    )


def _context(record: dict, event: str, source: str | None, session: str, now: str):
    """The projection's context for one delivery, and the projection (None when it failed); the
    delivery is logged as it is made."""
    ledgers, body = record["ledgers"], record["body"]
    projection = None
    try:
        ledgers.mkdir(parents=True, exist_ok=True)
        projection = project(
            body,
            ledgers / "words.jsonl",
            ledgers / "questions.jsonl",
            ledgers / "readings.jsonl",
            budget=record["budget"],
            now=now,
        )
        context = f"{_status_line(record, session)}\n{projection.text}"
    except Exception as error:  # shown to the agent in place of the projection
        projection = None
        context = (
            f"symphron: the projection failed ({type(error).__name__}: {error}); "
            f"read the record body at {body} before acting."
        )
    if source in PROJECTED_STARTS:
        context = (
            f"The session was {PROJECTED_STARTS[source]}; earlier projections in the conversation "
            f"are replaced by this one.\n{context}"
        )
    entry = {
        "at": now,
        "event": event,
        "source": source,
        "session": session,
        "chars": len(context),
        "ok": projection is not None,
        **(
            {
                "shortened": projection.shortened,
                "cut": projection.cut,
                "exceeded": projection.exceeded,
            }
            if projection
            else {}
        ),
    }
    try:
        with open(ledgers / "deliveries.jsonl", "a", encoding="utf-8") as log:
            log.write(json.dumps(entry) + "\n")
    except OSError as error:
        context += f"\n(symphron could not log this delivery: {error})"
    return context, projection


def _deliver(record: dict, event: str, source: str | None, session: str, now: str) -> dict:
    """The Claude Code hook output for one delivery."""
    context, projection = _context(record, event, source, session, now)
    output = {"hookSpecificOutput": {"hookEventName": event, "additionalContext": context}}
    if projection and (projection.shortened or projection.cut or projection.exceeded):
        output["systemMessage"] = (
            f"symphron: {projection.shortened} items shortened to their quotes, "
            f"{projection.cut} items cut{', over budget' if projection.exceeded else ''}; "
            f"the body is {record['body']}."
        )
    return output


def handle(
    payload: dict, home: Path, *, today: str | None = None, now: str | None = None
) -> dict | None:
    """The hook's output for one Claude Code payload, or None when there is nothing to say."""
    if not isinstance(payload, dict):
        return None
    event, session = payload.get("hook_event_name"), payload.get("session_id")
    if not (isinstance(event, str) and isinstance(session, str) and PLAIN_NAME.fullmatch(session)):
        return None
    source = payload.get("source") if isinstance(payload.get("source"), str) else None
    projects = event == "UserPromptSubmit" or (
        event == "SessionStart" and source in PROJECTED_STARTS
    )
    day = date.fromisoformat(today) if today else date.today()
    try:
        records = _records(home, day)
    except ConfigFault as fault:
        return (
            {
                "systemMessage": (
                    f"symphron: {home / 'config.toml'} cannot be used: {fault}. "
                    "No record is projected until it is fixed."
                )
            }
            if projects
            else None
        )
    record = _serving(records, session, payload.get("cwd"), day)
    if record is None:
        line = _outside(records, payload, event)
        return {"systemMessage": line} if line else None
    now = now or _now()
    if event == "Stop":
        transcript = payload.get("transcript_path")
        if isinstance(transcript, str):
            _update(record, session, now, read=_claude_code_reader(Path(transcript)))
        return None
    if projects:
        return _deliver(record, event, source, session, now)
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
        and PLAIN_NAME.fullmatch(session)
    ):
        return None
    projects = event == HERMES_PROJECTS
    day = date.fromisoformat(today) if today else date.today()
    try:
        records = _records(home, day)
    except ConfigFault as fault:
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
    record = _serving(records, session, payload.get("cwd"), day)
    if record is None:
        line = _outside(records, payload, event)
        return {"systemMessage": line} if line else None
    now = now or _now()
    if event == HERMES_UPDATES:
        _update(
            record,
            session,
            now,
            read=_hermes_reader(store or _hermes_store(), session),
        )
        return None
    context, _ = _context(record, event, None, session, now)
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
        and PLAIN_NAME.fullmatch(session)
    ):
        return None
    source = payload.get("source") if isinstance(payload.get("source"), str) else None
    projects = event == CODEX_PROJECTS or (event == CODEX_START and source in PROJECTED_STARTS)
    day = date.fromisoformat(today) if today else date.today()
    try:
        records = _records(home, day)
    except ConfigFault as fault:
        return (
            {
                "systemMessage": (
                    f"symphron: {home / 'config.toml'} cannot be used: {fault}. "
                    "No record is projected until it is fixed."
                )
            }
            if projects
            else None
        )
    record = _serving(records, session, payload.get("cwd"), day)
    if record is None:
        line = _outside(records, payload, event)
        return {"systemMessage": line} if line else None
    now = now or _now()
    if event == CODEX_UPDATES:
        transcript = payload.get("transcript_path")
        if isinstance(transcript, str):
            _update(record, session, now, read=_codex_reader(Path(transcript)))
        return None
    if projects:
        return _deliver(record, event, source, session, now)
    return None
