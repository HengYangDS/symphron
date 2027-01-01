"""The records a person declares: `record init` writes a declaration for a body the person keeps,
and `record status` reports each record from the same computation the delivery hook reads. The
declaration is written with `tomllib`'s grammar kept intact: one `[[record]]` table per record,
appended below whatever the file already holds, so a hand-written entry and a declared one stand
side by side."""

from __future__ import annotations

import datetime as dt
import hashlib
from collections import Counter
from pathlib import Path

from .. import reading
from .config import NAME, ConfigFault, _day, path_of, records
from .config import extend as config_extend
from .destinations import DestinationFault, counts
from .item_write import adopt, start
from .item_write.transaction import prepare_adoption, prepare_new
from .items import ItemFault, compare, latest_texts, load, render, require_ledger
from .ledgers import Ledgers
from .paths import real
from .record import LedgerBusy, LedgerFault, RewrittenWords
from .state import StateFault
from .view import BodyFault, body_defects, items_of, parse_body

# `record init` and `record status` report the same faults the hooks refuse the same file for.
RecordFault = ConfigFault
# The form, in UTC, of every time the delivery hook keeps, in the status beside the ledgers and in
# the delivery log; stored so that their readers and their order do not depend on the host's zone.
STAMP = reading.STAMP


def local_time(stamp: object) -> str:
    """A time the hook stamped, as this host's clock shows it, with its UTC offset; any other value,
    or a stamp the local clock cannot show, as it is."""
    if not isinstance(stamp, str):
        return str(stamp)
    try:
        moment = dt.datetime.strptime(stamp, STAMP)
        if moment.strftime(STAMP) != stamp:
            return stamp
        return moment.replace(tzinfo=dt.UTC).astimezone().isoformat(sep=" ")
    except ValueError, OverflowError, OSError:
        return str(stamp)


def _digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _declared(record: dict) -> str | None:
    """The body's hash as `record init` read it, kept beside the ledgers; None when the record was
    declared by hand."""
    try:
        kept = reading.loads(record["ledgers"].declared.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None
    value = kept.get("body") if isinstance(kept, dict) else None
    return value if isinstance(value, str) else None


def _report(record: dict, today: dt.date) -> dict:
    """One record's state. Item counts and defects come from the items ledger; the body is
    compared with the text the ledger generates, and a body that has gone or cannot be read is
    reported as such rather than failing the report."""
    ledger = record["ledgers"]
    fault, changed = None, None
    items: dict[str, int] | None = None
    defects: list[str] = []
    declared = _declared(record)
    current = "unknown"
    try:
        require_ledger(ledger, record["name"])
        stored = load(ledger)
        readings = latest_texts(ledger)
        expected = render(stored, readings)
        parsed = items_of(stored, readings)
    except ItemFault as error:
        fault = str(error)
    except (LedgerFault, BodyFault, OSError) as error:
        fault = f"the items ledger cannot be read ({error})"
    else:
        items = dict(sorted(Counter(item.state for item in parsed).items()))
        defects = body_defects(parsed, record["body"])
        try:
            data = record["body"].read_bytes()
        except OSError as error:
            fault = f"the body cannot be read ({error})"
        else:
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError as error:
                fault = f"the body cannot be read ({error})"
            else:
                current = _digest(data)
                if text != expected:
                    found = compare(text, expected)
                    changed = found[0] if found else None
    delivery = _deliveries(record)
    return {
        "name": record["name"],
        "body": str(record["body"]),
        "scope": [str(root) for root in record["scope"]],
        "sessions": record["sessions"],
        "conversations": record["conversations"],
        "chats": record["chats"],
        "until": record["until"].isoformat(),
        "expiry": "in force" if record.in_force(today) else "expired",
        "declared": declared or "unknown",
        "current": current,
        "unchanged": items is not None and fault is None and changed is None,
        "fault": fault,
        "changed": changed,
        "items": items,
        "total": sum(items.values()) if items is not None else None,
        "defects": defects,
        "update": _update_state(record),
        "delivery": delivery["at"] or "none",
        "delivery_chars": delivery["chars"],
        "carriers": delivery["agents"],
        "destinations": _destination_counts(record["ledgers"]),
        "unresolved": _unresolved(record["ledgers"]),
    }


def _unresolved(ledgers: Ledgers) -> dict:
    """The restatements no one entry's reading can claim, or the fault that keeps them from being
    computed: a damaged ledger is a state of the record, not a failure to report it."""
    try:
        states = ledgers.agreement()
    except (StateFault, LedgerFault, OSError) as fault:
        return {"fault": str(fault)}
    return {
        "items": [
            {
                "message_id": item.message_id,
                "text": item.text,
                "entries": list(item.entries),
            }
            for item in states.unresolved
        ]
    }


def _destination_counts(ledgers: Ledgers) -> dict:
    """Destination counts, or the fault that keeps them from being read: a damaged ledger is a
    state of the record, not a failure to report it."""
    try:
        return counts(ledgers)
    except (DestinationFault, LedgerFault, StateFault, OSError) as fault:
        return {"fault": str(fault)}


def _deliveries(record: dict) -> dict:
    """The last delivery's time, shown in this host's local time, and its size, and the agents whose
    carriers hold the record's projection, from the deliveries the hooks log: a prompt delivery
    writes no status file, so the delivery itself is what says which agent received it. Deliveries
    logged before the agent was recorded name none and are skipped."""
    path = record["ledgers"].deliveries
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError, UnicodeDecodeError:
        return {"at": None, "chars": None, "agents": ""}
    agents, at, chars = set(), None, None
    for line in lines:
        try:
            entry = reading.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict):
            continue
        agent = entry.get("agent")
        if not (isinstance(agent, str) and agent):
            continue
        agents.add(agent)
        if isinstance(entry.get("at"), str):
            at = entry["at"]
            size = entry.get("chars")
            chars = size if isinstance(size, int) else None
    return {
        "at": local_time(at) if at is not None else None,
        "chars": chars,
        "agents": ", ".join(sorted(agents)),
    }


def _update_state(record: dict) -> str:
    """The latest update outcome over the record's sessions, as the hook writes it."""
    folder = record["ledgers"].status_folder
    try:
        paths = sorted(folder.glob("*.json"))
    except OSError:
        return "none"
    latest, state = "", "none"
    for path in paths:
        try:
            status = reading.loads(path.read_text(encoding="utf-8"))
        except OSError, ValueError:
            continue
        if not isinstance(status, dict):
            continue
        stamp = status.get("updated_at") or status.get("failed_at") or status.get("started_at")
        if isinstance(stamp, str) and stamp > latest and isinstance(status.get("state"), str):
            behind, rows = status.get("behind"), status.get("behind_rows")
            latest, state = (
                stamp,
                f"{local_time(stamp)} {status['state']}"
                + (
                    f", {behind} bytes still to be read"
                    if isinstance(behind, int) and behind
                    else ""
                )
                + (f", {rows} rows still to be read" if isinstance(rows, int) and rows else ""),
            )
    return state


def in_force(home: Path, name: str | None) -> dict:
    """The declared record with this name that is in force today; refuses an unknown name and an
    expired record."""
    if not name:
        raise RecordFault("`--record` must name a declared record")
    today = dt.date.today()
    for record in records(home, today):
        if record["name"] == name:
            if not record.in_force(today):
                raise RecordFault(
                    f"record {name} expired on {record['until'].isoformat()}",
                    fix=f"symphron record extend --name {name} --until <YYYY-MM-DD>",
                )
            return record
    raise RecordFault(
        f"no record named {name}",
        fix="run `symphron record status` to see the declared records",
    )


def in_force_records(home: Path) -> list[dict]:
    """The declared records that are in force today."""
    today = dt.date.today()
    return [record for record in records(home, today) if record.in_force(today)]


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


def _whole(text: str) -> int:
    """The number a digit string names, or 0 when this host cannot convert it."""
    try:
        return int(text)
    except ValueError:
        return 0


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
    new: bool = False,
):
    """Declare a record: check the body, the scope or the sessions it serves, the name and the
    budget, write the declaration, create the ledgers folder, and return the record as `status`
    reports it. The body is read, never
    written. Nothing is written until every check has passed, and the declaration is written to a
    scratch file and moved into place in one step, so a refusal or a failed write leaves the
    configuration as it was."""
    if not body:
        raise RecordFault("`record init` needs `--body`, the Markdown file holding the words")
    try:
        path = Path(body).expanduser()
    except (ValueError, RuntimeError) as error:
        raise RecordFault(f"the body {body} is not a valid path ({error})") from None
    if not path.is_absolute():
        raise RecordFault(f"the body must be an absolute path (found {body!r})")
    try:
        stored_body = real(str(path))
    except (ValueError, RuntimeError) as error:
        raise RecordFault(f"the body {body} is not a valid path ({error})") from None
    data = None
    if path.is_file():
        if new:
            raise RecordFault(
                f"the body {path} already exists; `--new` needs a path that does not exist"
            )
        try:
            data = path.read_bytes()
        except OSError as error:
            raise RecordFault(f"the body {path} cannot be read ({error})") from None
    elif path.exists():
        raise RecordFault(f"the body {path} cannot be read")
    elif not new:
        raise RecordFault(f"the body {path} does not exist; give `--new` to start an empty record")
    if data is not None:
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
    if budget is not None and not (budget.isascii() and budget.isdigit() and _whole(budget) > 0):
        raise RecordFault(f"`--budget` must be a positive number of characters (found {budget!r})")
    roots = []
    for root in scope:
        if not root:
            raise RecordFault("a scope must be a directory, not an empty string")
        try:
            roots.append(real(root))
        except (ValueError, RuntimeError) as error:
            raise RecordFault(f"the scope {root} is not a valid path ({error})") from None
    for root in roots:
        if not root.is_dir():
            raise RecordFault(f"the scope {root} is not a directory")
    chosen = path.stem if name is None else name
    if not NAME.fullmatch(chosen):
        raise RecordFault(f"`--name` must be letters, digits, '.', '_' or '-' (found {chosen!r})")
    if until is None:
        raise RecordFault("`record init` needs `--until`, the date the record stops being in force")
    end = _day(until, chosen)
    config = path_of(home)
    ledgers = Ledgers(home.absolute() / "records" / chosen)
    if ledgers.folder.exists() and not ledgers.folder.is_dir():
        raise RecordFault(f"the ledgers folder {ledgers} cannot be created: a file is in its place")
    try:
        before = config.read_text(encoding="utf-8") if config.exists() else ""
    except (OSError, UnicodeDecodeError) as error:
        raise RecordFault(f"{config} cannot be read ({error})") from None
    declaration = [
        "[[record]]",
        f"name = {_quoted(chosen)}",
        f"body = {_quoted(str(stored_body))}",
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
    joined = before if not before or before.endswith("\n") else before + "\n"
    written = joined + "\n".join(declaration)
    today = dt.date.today()
    for record in records(home, today, before):
        if not record.in_force(today):
            continue
        listed = set(record["sessions"]) | set(record["conversations"])
        for kind, ids in (("session", sessions), ("conversation", conversations)):
            shared = sorted(set(ids) & listed)
            if shared:
                raise RecordFault(
                    f"record {record['name']!r} already serves {', '.join(shared)}, and one "
                    f"{kind} is served by one record"
                )
    added = next(record for record in records(home, today, written) if record["name"] == chosen)
    try:
        encoded = written.encode("utf-8")
    except UnicodeEncodeError as error:
        raise RecordFault(f"the record cannot be written ({error})") from None
    existing = (
        ledgers.items,
        ledgers.original,
        ledgers.words,
        ledgers.readings,
        ledgers.destinations,
    )
    if any(path.exists() for path in existing):
        raise RecordFault(
            f"the ledger folder {ledgers} already holds items; choose another `--name`"
        )
    try:
        if new:
            prepare_new(path)
        else:
            prepare_adoption(path, reading.now_stamp())
    except (ItemFault, OSError, LedgerFault) as error:
        raise RecordFault(f"the body {path} cannot be used ({error})") from None
    try:
        ledgers.folder.mkdir(parents=True, exist_ok=True)
        reading.replace_file(config, encoded)
    except OSError as error:
        raise RecordFault(f"the record cannot be written ({error})") from None
    try:
        if new:
            start(ledgers, path)
        else:
            adopt(ledgers, path, reading.now_stamp())
    except (
        ItemFault,
        LedgerBusy,
        LedgerFault,
        RewrittenWords,
        OSError,
        UnicodeEncodeError,
    ) as error:
        raise RecordFault(
            f"the record is declared, but {error}",
            impact=getattr(error, "impact", None) or "the record is declared",
        ) from None
    return _report(added, today)
