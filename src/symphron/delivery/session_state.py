"""The state the hook keeps for each session: beside a record's ledgers the status of its last
update, the cursor of each Claude Code session record read, the place each Codex log or Hermes
store was read to, and the status line the next projection states from them; beside the
configuration what the session was told of its record. Each file is replaced in one step."""

from __future__ import annotations

import contextlib
import hashlib
import json
from datetime import datetime
from pathlib import Path

from symphron import reading

from ..extraction import Cursor, conventions
from ..record.registry import local_time


def status_path(record: dict, session: str) -> Path:
    return record["ledgers"] / "status" / f"{session}.json"


def write_json(path: Path, value: dict) -> None:
    """Replace a file of state beside the ledgers in one step, so that a reader sees the old value
    or the new one."""
    reading.replace_file(path, (json.dumps(value) + "\n").encode("utf-8"))


def cursor_path(ledgers: Path, file: Path) -> Path:
    """Where the cursor of one session record is kept, named by a hash of the record's path."""
    name = hashlib.sha256(str(file).encode("utf-8")).hexdigest()[:16]
    return ledgers / "cursors" / f"{name}.json"


def cursors(ledgers: Path) -> dict[Path, Cursor]:
    """The cursors kept beside the ledgers, by the session record each belongs to. Each is written
    in one step, so one that cannot be read was changed by something else; the update stops on it
    and names it, rather than guess which record it belonged to."""
    folder, kept = ledgers / "cursors", {}
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else ():
        try:
            found = reading.loads(path.read_text(encoding="utf-8"))
            kept[Path(found["path"])] = Cursor.from_dict(found)
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(f"the cursor {path} cannot be read ({error})") from None
    return kept


def place_path(ledgers: Path, agent: str, file: Path, session: str | None = None) -> Path:
    """Where a read of one session record stopped: under the agent, named by a hash of the
    record's path — and, for a store holding several sessions, by the session too."""
    folder = ledgers / "cursors" / agent
    name = hashlib.sha256(str(file).encode("utf-8")).hexdigest()[:16]
    return folder / name / f"{session}.json" if session else folder / f"{name}.json"


def place(path: Path) -> dict | None:
    """The place a previous read of this record stopped at, or None when it was never read. One
    that cannot be read is named rather than taken for a record never read."""
    try:
        found = reading.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (ValueError, OSError) as error:
        raise ValueError(f"the place {path} cannot be read ({error})") from None
    if not isinstance(found, dict):
        raise ValueError(f"the place {path} holds no object")
    return found


def reach(status: dict) -> str:
    """What an update left: bytes or rows still to read, control questions waiting for their call
    result, and named sessions whose record is not there."""
    said = ""
    if isinstance(status.get("behind"), int) and status["behind"] > 0:
        said += (
            f" {status['behind']} bytes of the session records this record reads are still to be "
            "read, so a quote not yet verified may be among them; the next turns' ends continue."
        )
    if isinstance(status.get("behind_rows"), int) and status["behind_rows"] > 0:
        said += (
            f" {status['behind_rows']} rows of the store this record reads are still to be read; "
            "the next turns' ends continue."
        )
    if isinstance(status.get("waiting"), int) and status["waiting"] > 0:
        noun = "question" if status["waiting"] == 1 else "questions"
        verb = "waits" if status["waiting"] == 1 else "wait"
        said += (
            f" {status['waiting']} control {noun} {verb} for the result of their call, so the "
            "questions of that reply are not stored yet."
        )
    if isinstance(status.get("missing"), list) and status["missing"]:
        said += (
            f" No record of the sessions {', '.join(map(str, status['missing']))}, which this "
            "record names, was found beside this session's record or read before."
        )
    return said


def held_path(home: Path, agent: str, session: str) -> Path:
    """Where what a session was told is kept: beside the configuration and not beside a record's
    ledgers, so that a start which no record can serve still clears it."""
    return home / "held" / agent / f"{session}.json"


def forget(home: Path, agent: str, session: str) -> None:
    """A session that starts, or starts again, holds nothing of what it was told before."""
    path = held_path(home, agent, session)
    try:
        path.unlink(missing_ok=True)
    except OSError:
        with contextlib.suppress(OSError):
            path.write_text("", encoding="utf-8")  # the folder is closed, the file may not be


def hold(home: Path, agent: str, session: str, kept: dict) -> None:
    """Keep what a session was told. What cannot be kept up to date is dropped, so the next prompt
    says it again and never compares with something older."""
    try:
        write_json(held_path(home, agent, session), kept | {"session": session})
    except OSError:
        forget(home, agent, session)


def held(home: Path, agent: str, session: str, name: str) -> dict | None:
    """What the session was told of this record; None when it was told nothing, was told of
    another record, or what is kept cannot be read, and it then receives the projection."""
    try:
        found = reading.loads(held_path(home, agent, session).read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None
    if not isinstance(found, dict) or (found.get("record"), found.get("session")) != (
        name,
        session,
    ):
        return None
    items, waiting = found.get("items"), found.get("waiting") or []
    whole = isinstance(items, dict) and all(
        isinstance(mark, list) and len(mark) == 2 for mark in items.values()
    )
    whole = whole and isinstance(waiting, list) and all(isinstance(w, str) for w in waiting)
    return found if whole else None


def _status(record: dict, session: str) -> dict | None:
    """The session's status, empty when no update ran, None when it cannot be read."""
    try:
        found = reading.loads(status_path(record, session).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except OSError, ValueError:
        return None
    return found if isinstance(found, dict) else None


def _may_still_run(started: object, now: str) -> bool:
    """Whether an update is younger than the time a client gives the hook that runs it."""
    try:
        age = datetime.fromisoformat(now) - datetime.fromisoformat(started)
    except TypeError, ValueError:
        return False
    return abs(age.total_seconds()) < conventions()["hook"]["timeout_seconds"]


def trouble(
    record: dict, session: str, before: dict, now: str, ended: bool | None = None
) -> tuple[str | None, str]:
    """What there is to say of the ledgers, None when they are in order, and what is left to read
    as last told: an update that failed, did not finish or cannot be read; a turn that ended
    without one; or a change in what is left to read since `before`, which the session was told.
    `ended` says whether a turn ended since the session's previous prompt, None when unknown."""
    status = _status(record, session)
    if status is None:
        where = status_path(record, session)
        return f"The ledger status at {where} cannot be read.", before.get("unread", "")
    state, asked = status.get("state"), before.get("prompt")
    if state == "failed":
        when = local_time(status.get("failed_at"))
        said = f"Ledger update failed at {when}: {status.get('error')}.{reach(status)}"
        return said, before.get("unread", "")
    if state == "running" and _may_still_run(status.get("started_at"), now):
        return None, before.get("unread", "")
    if state == "running":
        when = local_time(status.get("started_at"))
        said = f"The ledger update started at {when} has not finished."
        return said, before.get("unread", "")
    updated, unread = status.get("updated_at"), reach(status).strip()
    late = not isinstance(updated, str) or (isinstance(asked, str) and updated < asked)
    if asked and late and ended is not False:
        if isinstance(updated, str):
            since = f" since {local_time(updated)}: what was said after it"
        else:
            since = ": what was said"
        said = f"No ledger update ran in this session{since} may not be stored yet."
        return said, unread
    return (unread if unread and unread != before.get("unread", "") else None), unread
