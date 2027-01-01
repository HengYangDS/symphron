"""The state the hook keeps for each session: beside a record's ledgers the status of its last
update, the cursor of each Claude Code session record read, the place each Codex log or Hermes
store was read to, and the status line the next projection states from them; beside the
configuration what the session was told of its record. Each file is replaced in one step."""

from __future__ import annotations

import contextlib
import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from symphron import reading

from ..record.registry import STAMP, local_time


def _stamped(value: object) -> bool:
    """Whether a time is one the hook stamped: a UTC stamp that reads back unchanged."""
    if not isinstance(value, str):
        return False
    try:
        return datetime.strptime(value, STAMP).strftime(STAMP) == value
    except ValueError:
        return False


def status_path(record: dict, session: str) -> Path:
    return record["ledgers"].status(session)


def write_json(path: Path, value: dict) -> None:
    """Replace a file of state beside the ledgers in one step, so that a reader sees the old value
    or the new one."""
    reading.replace_file(path, (json.dumps(value) + "\n").encode("utf-8"))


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


@dataclass(frozen=True)
class Told:
    """What a session was told of one record: the marks of the items it last received, those
    shown, what is left to read, the destination list it was given and the prompt's time."""

    record: str
    items: dict | None = None
    unread: str = ""
    waiting: list[str] | None = None
    shown: list[str] | None = None
    prompt: str | None = None

    def to_dict(self) -> dict:
        kept = {
            "record": self.record,
            "items": self.items,
            "unread": self.unread,
            "waiting": self.waiting,
        }
        if self.shown is not None:
            kept["shown"] = self.shown
        if self.prompt is not None:
            kept["prompt"] = self.prompt
        return kept

    @classmethod
    def from_dict(cls, found: dict) -> Told:
        """The held state read back; a field that is not the shape it was written with raises
        ValueError, so a damaged file counts as nothing told."""
        items, waiting = found.get("items"), found.get("waiting")
        shown, unread = found.get("shown"), found.get("unread", "")
        whole = items is None or (
            isinstance(items, dict)
            and all(isinstance(mark, list) and len(mark) == 2 for mark in items.values())
        )
        whole = whole and (
            waiting is None
            or isinstance(waiting, list)
            and all(isinstance(w, str) for w in waiting)
        )
        whole = whole and (
            shown is None or isinstance(shown, list) and all(isinstance(s, str) for s in shown)
        )
        whole = whole and ("prompt" not in found or isinstance(found["prompt"], str))
        whole = whole and isinstance(unread, str)
        if not whole:
            raise ValueError("the held state does not hold the shape it was written with")
        return cls(
            record=found["record"],
            items=items,
            unread=unread,
            waiting=waiting,
            shown=shown,
            prompt=found.get("prompt"),
        )


def held_path(home: Path, agent: str, session: str) -> Path:
    """Where what a session was told is kept: beside the configuration and not beside a record's
    ledgers, so that a start which no record can serve still clears it."""
    return home / "held" / agent / f"{session}.json"


def forget(home: Path, agent: str, session: str) -> None:
    """A session that starts, or starts again, holds nothing of what it was told before; the time
    of its last prompt stays, so the next prompt still tells a lapse since then."""
    path = held_path(home, agent, session)
    try:
        found = reading.loads(path.read_text(encoding="utf-8"))
        told = Told.from_dict(found) if isinstance(found, dict) else None
    except OSError, ValueError, KeyError:
        told = None
    if told is not None and told.prompt is not None and isinstance(found.get("session"), str):
        kept = Told(record=told.record, prompt=told.prompt)
        try:
            write_json(path, kept.to_dict() | {"session": found["session"]})
            return
        except OSError:
            pass
    try:
        path.unlink(missing_ok=True)
    except OSError:
        with contextlib.suppress(OSError):
            path.write_text("", encoding="utf-8")
        with contextlib.suppress(OSError):
            if path.exists() and path.stat().st_size:
                os.truncate(path, 0)


def hold(home: Path, agent: str, session: str, told: Told) -> None:
    """Keep what a session was told. What cannot be kept up to date is dropped, so the next prompt
    says it again and never compares with something older."""
    try:
        write_json(held_path(home, agent, session), told.to_dict() | {"session": session})
    except OSError:
        forget(home, agent, session)


def held(home: Path, agent: str, session: str, name: str, every_turn: bool = False) -> Told | None:
    """What the session was told of this record; None when it was told nothing, was told of
    another record, or what is kept cannot be read, and it then receives the projection. A client
    that does not keep a hook's text (`every_turn`) is only told the prompt's time."""
    try:
        found = reading.loads(held_path(home, agent, session).read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None
    if not isinstance(found, dict) or (found.get("record"), found.get("session")) != (
        name,
        session,
    ):
        return None
    try:
        told = Told.from_dict(found)
    except ValueError:
        return None
    return Told(record=told.record, prompt=told.prompt) if every_turn else told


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
    """Whether an update is younger than its own time limit."""
    from .sources import update_limit

    try:
        age = datetime.fromisoformat(now) - datetime.fromisoformat(started)
    except TypeError, ValueError:
        return False
    return abs(age.total_seconds()) <= update_limit()


def trouble(
    record: dict, session: str, before: Told | None, now: str, ended: bool | None = None
) -> tuple[str | None, str]:
    """What there is to say of the ledgers, None when they are in order, and what is left to read
    as last told: an update that failed, did not finish or cannot be read; a turn that ended
    without one; or a change in what is left to read since `before`, which the session was told.
    `ended` says whether a turn ended since the session's previous prompt, None when unknown."""
    was = before.unread if before else ""
    asked = before.prompt if before else None
    status = _status(record, session)
    if status is None:
        where = status_path(record, session)
        return f"The ledger status at {where} cannot be read.", was
    state = status.get("state")
    if state == "failed":
        stamp = status.get("failed_at")
        when = f" at {local_time(stamp)}" if isinstance(stamp, str) else ""
        said = f"Ledger update failed{when}: {status.get('error')}.{reach(status)}"
        return said, was
    if state == "running" and _may_still_run(status.get("started_at"), now):
        return None, was
    if state == "running":
        try:
            datetime.fromisoformat(status.get("started_at"))
        except TypeError, ValueError:
            where = status_path(record, session)
            return f"The ledger status at {where} cannot be read.", was
        when = local_time(status.get("started_at"))
        said = f"The ledger update started at {when} has not finished."
        return said, was
    updated, unread = status.get("updated_at"), reach(status).strip()
    late = not _stamped(updated) or (isinstance(asked, str) and updated < asked)
    if asked and late and ended is not False:
        if isinstance(updated, str):
            since = f" since {local_time(updated)}: what was said after it"
        else:
            since = ": what was said"
        said = f"No ledger update ran in this session{since} may not be stored yet."
        return said, unread
    return (unread if unread and unread != was else None), unread
