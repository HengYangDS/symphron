"""The records a person declares: `record init` writes a declaration for a body the person keeps,
and `record status` reports each record from the same computation the delivery hook reads. The
declaration is written with `tomllib`'s grammar kept intact: one `[[record]]` table per record,
appended below whatever the file already holds, so a hand-written entry and a declared one stand
side by side."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

from .config import NAME, ConfigFault, _day, overlap, path_of, real, records
from .config import extend as config_extend
from .view import BodyFault, parse_body

# `record init` and `record status` report the same faults the hooks refuse the same file for.
RecordFault = ConfigFault
# The form, in UTC, of every time the delivery hook keeps, in the status beside the ledgers and in
# the delivery log; stored so that their readers and their order do not depend on the host's zone.
STAMP = "%Y-%m-%dT%H:%M:%SZ"


def local_time(stamp: object) -> str:
    """A time the hook stamped, as this host's clock shows it, with its UTC offset; any other value,
    or a stamp the local clock cannot show, as it is."""
    try:
        moment = dt.datetime.strptime(stamp, STAMP).replace(tzinfo=dt.UTC)
        return moment.astimezone().isoformat(sep=" ")
    except TypeError, ValueError, OverflowError, OSError:
        return str(stamp)


def _digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _declared(record: dict) -> str | None:
    """The body's hash as `record init` read it, kept beside the ledgers; None when the record was
    declared by hand."""
    try:
        kept = json.loads((record["ledgers"] / "declared.json").read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None
    value = kept.get("body") if isinstance(kept, dict) else None
    return value if isinstance(value, str) else None


def _items(data: bytes) -> dict[str, int]:
    """The body's items by state; a body the grammar refuses has none to count, and its fault is
    reported instead of raised."""
    try:
        items = parse_body(data.decode("utf-8"))
    except UnicodeDecodeError, BodyFault:
        return {}
    return dict(sorted(Counter(item.state for item in items).items()))


def _report(record: dict, today: dt.date) -> dict:
    """One record's state. A body that has gone, is not UTF-8, or is one the grammar refuses is
    reported as such: a body the product cannot read is a state of the record, not a failure to
    report it."""
    fault = None
    try:
        data = record["body"].read_bytes()
    except OSError as error:
        data, fault = None, f"the body cannot be read ({error})"
    if data is not None:
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as error:
            data, fault = None, f"the body cannot be read ({error})"
    if data is not None:
        try:
            parse_body(data.decode("utf-8"))
        except BodyFault as error:
            data, fault = None, f"the body cannot be read ({error})"
    declared = _declared(record)
    items = _items(data) if data is not None else {}
    current = _digest(data) if data is not None else "unknown"
    delivery = _delivery(record)
    return {
        "name": record["name"],
        "body": str(record["body"]),
        "scope": [str(root) for root in record["scope"]],
        "sessions": record["sessions"],
        "conversations": record["conversations"],
        "until": record["until"].isoformat(),
        "expiry": "expired" if record["until"] < today else "in force",
        "declared": declared or "unknown",
        "current": current,
        "unchanged": data is not None and (declared is None or declared == current),
        "fault": fault,
        "items": items,
        "total": sum(items.values()),
        "update": _update_state(record),
        "delivery": delivery["at"] or "none",
        "delivery_chars": delivery["chars"],
        "carriers": _carriers(record),
    }


def _carriers(record: dict) -> str:
    """The agents whose carriers hold the record's projection, from the deliveries the hooks log:
    a prompt delivery writes no status file, so the delivery itself is what says which agent
    received it. Deliveries logged before the agent was recorded name none and are skipped."""
    path = record["ledgers"] / "deliveries.jsonl"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError, UnicodeDecodeError:
        return ""
    agents = set()
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        agent = entry.get("agent") if isinstance(entry, dict) else None
        if isinstance(agent, str) and agent:
            agents.add(agent)
    return ", ".join(sorted(agents))


def _delivery(record: dict) -> dict:
    """The last delivery's time, shown in this host's local time, and its size, as the hook logs
    them."""
    path = record["ledgers"] / "deliveries.jsonl"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError, UnicodeDecodeError:
        return {"at": None, "chars": None}
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and isinstance(entry.get("at"), str):
            chars = entry.get("chars")
            return {
                "at": local_time(entry["at"]),
                "chars": chars if isinstance(chars, int) else None,
            }
    return {"at": None, "chars": None}


def _update_state(record: dict) -> str:
    """The latest update outcome over the record's sessions, as the hook writes it."""
    folder = record["ledgers"] / "status"
    try:
        paths = sorted(folder.glob("*.json"))
    except OSError:
        return "none"
    latest, state = "", "none"
    for path in paths:
        try:
            status = json.loads(path.read_text(encoding="utf-8"))
        except OSError, ValueError:
            continue
        if not isinstance(status, dict):
            continue
        stamp = status.get("updated_at") or status.get("failed_at") or status.get("started_at")
        if isinstance(stamp, str) and stamp > latest and isinstance(status.get("state"), str):
            behind = status.get("behind")
            latest, state = (
                stamp,
                f"{local_time(stamp)} {status['state']}"
                + (
                    f", {behind} bytes still to be read"
                    if isinstance(behind, int) and behind
                    else ""
                ),
            )
    return state


def states(home: Path) -> list[dict]:
    """Every record with its state, as `record status` prints it."""
    return [_report(record, dt.date.today()) for record in records(home, dt.date.today())]


def extend(home: Path, *, name: str | None, until: str | None) -> dict:
    """Give a declared record a later end date, then report it as `status` does. The command is
    what an expired record's own line names, so it takes the record by name and nothing else."""
    if not name:
        raise RecordFault("`record extend` needs `--name`, the record to extend")
    if until is None:
        raise RecordFault("`record extend` needs `--until`, the new end date written YYYY-MM-DD")
    today = dt.date.today()
    config_extend(home, name, until, today)
    found = next(record for record in records(home, today) if record["name"] == name)
    return _report(found, today)


def _quoted(value: str) -> str:
    """A TOML basic string: the characters the grammar reserves, and every character a path may
    hold that the grammar would refuse outside an escape."""
    out = []
    for char in value:
        if char in '\\"':
            out.append("\\" + char)
        elif char < " " or char == "\x7f":
            out.append(f"\\u{ord(char):04x}")
        else:
            out.append(char)
    return '"' + "".join(out) + '"'


def declare(
    home: Path,
    *,
    body: str | None,
    scope: list[str],
    name: str | None,
    until: str | None,
    sessions: list[str] = (),
    conversations: list[str] = (),
    budget: str | None = None,
):
    """Declare a record: check the body, the scope or the sessions it serves, the name and the
    budget, write the declaration, create the ledgers folder, and return the record as `status`
    reports it. The body is read, never
    written. Nothing is written until every check has passed, and the declaration is written to a
    scratch file and moved into place in one step, so a refusal or a failed write leaves the
    configuration as it was."""
    if not body:
        raise RecordFault("`record init` needs `--body`, the Markdown file holding the words")
    path = Path(body).expanduser()
    if not path.is_absolute():
        raise RecordFault(f"the body must be an absolute path (found {body!r})")
    data = path.read_bytes() if path.is_file() else None
    if data is None:
        raise RecordFault(f"the body {path} cannot be read")
    try:
        parse_body(data.decode("utf-8"))
    except UnicodeDecodeError as error:
        raise RecordFault(f"the body {path} is not UTF-8 ({error})") from None
    except BodyFault as error:
        raise RecordFault(f"the body {path} cannot be read ({error})") from None
    if not scope and not sessions and not conversations:
        raise RecordFault(
            "`record init` needs `--scope`, a directory the record is in force in, or "
            "`--session` or `--conversation`, an id of a session it serves"
        )
    for given in (*sessions, *conversations):
        if not NAME.fullmatch(given):
            raise RecordFault(
                f"a session or conversation id must be letters, digits, '.', '_' or '-' "
                f"(found {given!r})"
            )
    if budget is not None and not (budget.isascii() and budget.isdigit() and int(budget) > 0):
        raise RecordFault(f"`--budget` must be a positive number of characters (found {budget!r})")
    roots = [real(root) for root in scope]
    for root in roots:
        if not root.is_dir():
            raise RecordFault(f"the scope {root} is not a directory")
    declared = records(home, dt.date.today())
    chosen = name or path.stem
    if not NAME.fullmatch(chosen):
        raise RecordFault(f"`--name` must be letters, digits, '.', '_' or '-' (found {chosen!r})")
    if any(record["name"] == chosen for record in declared):
        raise RecordFault(f"a record named {chosen!r} is already declared")
    if until is None:
        raise RecordFault("`record init` needs `--until`, the date the record stops being in force")
    end = _day(until, chosen)
    overlap(declared, roots)
    for record in declared:
        held = set(record["sessions"]) & set(sessions) or set(record["conversations"]) & set(
            conversations
        )
        if held and record["until"] >= dt.date.today():
            raise RecordFault(
                f"record {record['name']!r} already serves {', '.join(sorted(held))}, and one "
                "session is served by one record"
            )
    config = path_of(home)
    ledgers = home.absolute() / "records" / chosen
    if ledgers.exists() and not ledgers.is_dir():
        raise RecordFault(f"the ledgers folder {ledgers} cannot be created: a file is in its place")
    before = config.read_text(encoding="utf-8") if config.exists() else ""
    declaration = [
        "[[record]]",
        f"name = {_quoted(chosen)}",
        f"body = {_quoted(str(path))}",
        *(["scope = [" + ", ".join(_quoted(str(root)) for root in roots) + "]"] if roots else []),
        *([f"sessions = [{', '.join(_quoted(s) for s in sessions)}]"] if sessions else []),
        *(
            [f"conversations = [{', '.join(_quoted(c) for c in conversations)}]"]
            if conversations
            else []
        ),
        *([f"budget = {int(budget)}"] if budget is not None else []),
        f"until = {_quoted(end.isoformat())}",
        "",
    ]
    config.parent.mkdir(parents=True, exist_ok=True)
    scratch = config.with_name(f"{config.name}.{os.getpid()}.tmp")
    joined = before if not before or before.endswith("\n") else before + "\n"
    try:
        scratch.write_text(joined + "\n".join(declaration), encoding="utf-8")
        ledgers.mkdir(parents=True, exist_ok=True)
        os.replace(scratch, config)
    except OSError as error:
        scratch.unlink(missing_ok=True)
        raise RecordFault(f"the record cannot be written ({error})") from None
    try:
        (ledgers / "declared.json").write_text(
            json.dumps({"body": _digest(data), "adopted_at": dt.datetime.now(dt.UTC).isoformat()})
            + "\n",
            encoding="utf-8",
        )
    except OSError as error:
        raise RecordFault(
            f"the record is declared, but its adoption note cannot be written ({error})"
        ) from None
    added = next(r for r in records(home, dt.date.today()) if r["name"] == chosen)
    return _report(added, dt.date.today())
