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
import re
import tomllib
from collections import Counter
from pathlib import Path

from .view import parse_body

DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


class RecordFault(Exception):
    """The record cannot be declared or reported as asked."""


def _config(home: Path) -> Path:
    return home / "config.toml"


def _read(home: Path) -> list[dict]:
    """The `[[record]]` tables of the configuration, checked only as far as this command needs:
    each has a name, an absolute body and an end date."""
    path = _config(home)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except (OSError, UnicodeDecodeError) as error:
        raise RecordFault(f"{path} cannot be read ({error})") from None
    try:
        tables = tomllib.loads(text).get("record", [])
    except tomllib.TOMLDecodeError as error:
        raise RecordFault(f"{path} is not valid TOML ({error})") from None
    if not (isinstance(tables, list) and all(isinstance(t, dict) for t in tables)):
        raise RecordFault(f"{path}: `record` must be a list of [[record]] tables")
    found, names = [], set()
    for table in tables:
        name = table.get("name")
        if not (isinstance(name, str) and NAME.fullmatch(name)):
            raise RecordFault(f"{path}: a record needs `name`, a plain name (found {name!r})")
        if name in names:
            raise RecordFault(f"{path}: two records are named {name!r}")
        names.add(name)
        body = table.get("body")
        if not (isinstance(body, str) and Path(body).expanduser().is_absolute()):
            raise RecordFault(
                f"{path}: record {name!r} needs `body`, an absolute path (found {body!r})"
            )
        found.append(
            {
                "name": name,
                "body": Path(body).expanduser(),
                "scope": [_root(root) for root in _list(table.get("scope"), name, "scope")],
                "sessions": _list(table.get("sessions"), name, "sessions"),
                "until": _day(table.get("until"), name),
                "ledgers": _root(table["ledgers"])
                if isinstance(table.get("ledgers"), str) and table["ledgers"]
                else home.absolute() / "records" / name,
            }
        )
    return found


def _list(value, name: str, field: str) -> list[str]:
    if value is None:
        return []
    if not (isinstance(value, list) and all(isinstance(v, str) and v for v in value)):
        raise RecordFault(f"record {name!r} has a `{field}` that is not a list of paths or ids")
    return value


def _root(value: str) -> Path:
    return Path(os.path.abspath(Path(value).expanduser()))


def _day(value, name: str) -> dt.date:
    if isinstance(value, str) and DAY.fullmatch(value):
        try:
            return dt.date.fromisoformat(value)
        except ValueError:
            pass
    raise RecordFault(f"record {name!r} needs `until`, a date written YYYY-MM-DD (found {value!r})")


def _digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _last(path: Path, key: str) -> str | None:
    """The `key` of the last readable line of an append-only ledger, or None when it is absent."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError, OSError, UnicodeDecodeError:
        return None
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and isinstance(entry.get(key), str):
            return entry[key]
    return None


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
    return dict(sorted(Counter(item.state for item in parse_body(data.decode("utf-8"))).items()))


def _report(record: dict, today: dt.date) -> dict:
    """One record's state. A body that has gone or cannot be read is reported as such, since a
    deleted body is a state of the record, not a failure to report it."""
    try:
        data = record["body"].read_bytes()
    except OSError as error:
        data, fault = None, f"the body cannot be read ({error})"
    else:
        fault = None
    declared = _declared(record)
    items = _items(data) if data is not None else {}
    current = _digest(data) if data is not None else "unknown"
    return {
        "name": record["name"],
        "body": record["body"],
        "scope": record["scope"],
        "sessions": record["sessions"],
        "until": record["until"].isoformat(),
        "expiry": "expired" if record["until"] < today else "in force",
        "declared": declared or "unknown",
        "current": current,
        "unchanged": data is not None and (declared is None or declared == current),
        "fault": fault,
        "items": items,
        "total": sum(items.values()),
        "update": _update_state(record),
        "delivery": _last(record["ledgers"] / "deliveries.jsonl", "at") or "none",
    }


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
        stamp = status.get("updated_at") or status.get("failed_at") or status.get("started_at")
        if isinstance(stamp, str) and stamp > latest and isinstance(status.get("state"), str):
            latest, state = stamp, f"{stamp} {status['state']}"
    return state


def states(home: Path) -> list[dict]:
    """Every record with its state, as `record status` prints it."""
    return [_report(record, dt.date.today()) for record in _read(home)]


def _overlap(records: list[dict], name: str, scopes: list[Path]) -> None:
    for record in records:
        for held in record["scope"]:
            for root in scopes:
                for inner, outer in ((root, held), (held, root)):
                    if inner == outer or outer in inner.parents:
                        raise RecordFault(
                            f"record {record['name']!r} already holds {outer}; the scope {inner} "
                            "lies inside it, and two records never overlap"
                        )


def _quoted(value: str) -> str:
    """A TOML basic string; a path holds no control characters, so escaping is only the few
    characters the grammar reserves."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def declare(home: Path, *, body: str | None, scope: list[str], name: str | None, until: str | None):
    """Declare a record: check the body and the scope, write the declaration, create the ledgers
    folder, and return the record as `status` reports it. The body is read, never written."""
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
    if not scope:
        raise RecordFault("`record init` needs `--scope`, the directory the record is in force in")
    roots = [_root(root) for root in scope]
    for root in roots:
        if not root.is_dir():
            raise RecordFault(f"the scope {root} is not a directory")
    records = _read(home)
    chosen = name or path.stem
    if not NAME.fullmatch(chosen):
        raise RecordFault(f"`--name` must be letters, digits, '.', '_' or '-' (found {chosen!r})")
    if any(record["name"] == chosen for record in records):
        raise RecordFault(f"a record named {chosen!r} is already declared")
    if until is None:
        raise RecordFault("`record init` needs `--until`, the date the record stops being in force")
    end = _day(until, chosen)
    _overlap(records, chosen, roots)
    ledgers = home.absolute() / "records" / chosen
    config = _config(home)
    before = config.read_text(encoding="utf-8") if config.exists() else ""
    declaration = [
        "[[record]]",
        f"name = {_quoted(chosen)}",
        f"body = {_quoted(str(path))}",
        "scope = [" + ", ".join(_quoted(str(root)) for root in roots) + "]",
        f"until = {_quoted(end.isoformat())}",
        "",
    ]
    config.parent.mkdir(parents=True, exist_ok=True)
    scratch = config.with_name(f"{config.name}.{os.getpid()}.tmp")
    joined = before if not before or before.endswith("\n") else before + "\n"
    scratch.write_text(joined + "\n".join(declaration), encoding="utf-8")
    os.replace(scratch, config)
    ledgers.mkdir(parents=True, exist_ok=True)
    (ledgers / "declared.json").write_text(
        json.dumps({"body": _digest(data), "adopted_at": dt.datetime.now(dt.UTC).isoformat()})
        + "\n",
        encoding="utf-8",
    )
    record = next(r for r in _read(home) if r["name"] == chosen)
    return _report(record, dt.date.today())
