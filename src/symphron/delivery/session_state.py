"""The state the hook keeps beside a record's ledgers for each session: the status of its last
update, the cursor of each Claude Code session record read, the place each Codex log or Hermes
store was read to, and the status line the next projection states from them. Each file is
replaced in one step."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from symphron import reading

from ..extraction import Cursor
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


def trouble(record: dict, session: str) -> str | None:
    """The status line when the session's last update failed, did not finish or cannot be read."""
    path = status_path(record, session)
    try:
        status = reading.loads(path.read_text(encoding="utf-8"))
        fine = isinstance(status, dict) and status.get("state") == "done"
    except FileNotFoundError:
        fine = True  # no turn has ended yet, so there was no update to fail
    except OSError, ValueError:
        fine = False
    return None if fine else status_line(record, session)


def status_line(record: dict, session: str) -> str:
    path = status_path(record, session)
    try:
        status = reading.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return (
            "Ledgers not updated yet for this session: quotes are checked against the words "
            "stored so far."
        )
    except OSError, ValueError:
        status = None
    state = status.get("state") if isinstance(status, dict) else None
    if state == "done":
        return f"Ledgers updated {local_time(status.get('updated_at'))}.{reach(status)}"
    if state == "failed":
        return (
            f"Ledger update failed at {local_time(status.get('failed_at'))}: "
            f"{status.get('error')}. Quotes are checked against the words stored so far."
            f"{reach(status)}"
        )
    if state == "running":
        return (
            f"A ledger update started at {local_time(status.get('started_at'))} and has not "
            "finished (it may have been stopped); quotes are checked against the words stored "
            "before it."
        )
    return (
        f"The ledger status at {path} cannot be read; quotes are checked against the words "
        "stored so far."
    )
