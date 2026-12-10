"""The person's configuration: the `[[record]]` tables of `config.toml`, and the two questions the
delivery hooks and `record status` ask of them — which record serves a session, and whether a
directory is in any record's scope. One owner, so the three agree; no other module parses the
file."""

from __future__ import annotations

import datetime as dt
import os
import re
import tomllib
from pathlib import Path

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


class ConfigFault(Exception):
    """The person's configuration cannot be used as it is."""


def path_of(home: Path) -> Path:
    return home / "config.toml"


def real(value: str) -> Path:
    """An absolute path with its symbolic links resolved, so that two spellings of one place
    compare and contain alike."""
    return Path(os.path.realpath(Path(value).expanduser()))


def _absolute(value, name: str, field: str) -> Path:
    if not (isinstance(value, str) and value):
        raise ConfigFault(f"record {name!r} needs `{field}`, a path")
    expanded = Path(value).expanduser()
    if not expanded.is_absolute():
        raise ConfigFault(
            f"record {name!r} has a `{field}` that is not an absolute path: {value!r}"
        )
    return real(value)


def _day(value, name: str) -> dt.date:
    """A date written `YYYY-MM-DD`, quoted or not: TOML's own date parses to a date, and a hand
    written file may hold either."""
    if isinstance(value, dt.date) and not isinstance(value, dt.datetime):
        return value
    if isinstance(value, str) and DAY.fullmatch(value):
        try:
            return dt.date.fromisoformat(value)
        except ValueError:
            pass
    raise ConfigFault(
        f"record {name!r} needs `until`, an end date written YYYY-MM-DD (found {value!r})"
    )


def _inside_one_another(one: Path, other: Path) -> bool:
    return one == other or other in one.parents or one in other.parents


def records(home: Path, today: dt.date) -> list[dict]:
    """Every record the configuration declares, checked. A file that cannot be read or parsed, a
    record missing a name, an absolute body, a scope or an end date, two records sharing a name,
    ledgers or overlapping scopes, or one session listed by two records in force: each is a fault,
    and the caller shows it rather than guessing."""
    path = path_of(home)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except (OSError, UnicodeDecodeError) as error:
        raise ConfigFault(f"{path} cannot be read ({error})") from None
    try:
        tables = tomllib.loads(text).get("record", [])
    except tomllib.TOMLDecodeError as error:
        raise ConfigFault(f"{path} is not valid TOML ({error})") from None
    if not (isinstance(tables, list) and all(isinstance(t, dict) for t in tables)):
        raise ConfigFault(f"{path}: `record` must be a list of [[record]] tables")
    found, served, ledgers_of, scopes_of = [], {}, {}, []
    for table in tables:
        name = table.get("name")
        if not (isinstance(name, str) and NAME.fullmatch(name)):
            raise ConfigFault(
                f"{path}: a record needs `name`, a plain name of letters, digits, '.', '_' or '-' "
                f"(found {name!r})"
            )
        if any(record["name"] == name for record in found):
            raise ConfigFault(f"{path}: two records are named {name!r}")
        sessions = table.get("sessions")
        if sessions is not None and not (
            isinstance(sessions, list)
            and all(isinstance(s, str) and NAME.fullmatch(s) for s in sessions)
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
            "until": _day(table.get("until"), name),
            "ledgers": _absolute(table["ledgers"], name, "ledgers")
            if "ledgers" in table
            else home.absolute() / "records" / name,
        }
        shared = ledgers_of.setdefault(os.path.realpath(record["ledgers"]), name)
        if shared != name:
            raise ConfigFault(
                f"records {shared!r} and {name!r} share the ledgers {record['ledgers']}"
            )
        for root in record["scope"]:
            for other, held in scopes_of:
                if _inside_one_another(root, held):
                    raise ConfigFault(
                        f"records {other!r} and {name!r} overlap: the scopes {root} and {held} lie "
                        "inside one another, and two records never overlap"
                    )
            scopes_of.append((name, root))
        if record["until"] >= today:
            for session in record["sessions"]:
                if served.setdefault(session, name) != name:
                    raise ConfigFault(
                        f"session {session} is listed by records {served[session]!r} and "
                        f"{name!r}, both in force"
                    )
        found.append(record)
    return found


def overlap(records: list[dict], scopes: list[Path]) -> None:
    """Refuse scopes that overlap a declared record's or one another, naming both: choosing
    between two records at projection time would rest on a precedence rule the person cannot see."""
    for other, held in [(record["name"], root) for record in records for root in record["scope"]]:
        for root in scopes:
            if _inside_one_another(root, held):
                raise ConfigFault(
                    f"record {other!r} already holds {held}; the scope {root} overlaps it, and "
                    "two records never overlap"
                )
    for first, one in enumerate(scopes):
        for other in scopes[first + 1 :]:
            if _inside_one_another(one, other):
                raise ConfigFault(
                    f"the scopes {one} and {other} overlap one another, and two records never "
                    "overlap"
                )


def folder_of(cwd) -> Path | None:
    """The working directory a payload names, with its symbolic links resolved, so that `/tmp` and
    `/private/tmp` are the one place they are; None when the payload names none."""
    if not (isinstance(cwd, str) and cwd):
        return None
    return real(cwd)


def covers(record: dict, folder: Path) -> bool:
    return any(folder == root or root in folder.parents for root in record["scope"])


def serving(records: list[dict], session: str, cwd, today: dt.date) -> dict | None:
    """The record that serves this session: one whose scope holds the working directory, or one
    that names the session while declaring no scope; narrowed by `sessions` when a record names
    them, and only before the record's end date."""
    folder = folder_of(cwd)
    for record in records:
        if record["until"] < today:
            continue
        if record["sessions"] and session not in record["sessions"]:
            continue
        if not record["scope"]:
            if session in record["sessions"]:
                return record
            continue
        if folder is not None and covers(record, folder):
            return record
    return None


def outside(records: list[dict], cwd) -> str | None:
    """One line naming a directory that lies in no record's scope, for a session starting there;
    None when the directory is in one, when every record serves by session id instead of by scope,
    or when the payload names no directory. A record past its end date still holds its scope, so
    its directories get this line no more than any other covered one."""
    folder = folder_of(cwd)
    if folder is None or not any(record["scope"] for record in records):
        return None
    if any(covers(record, folder) for record in records):
        return None
    return (
        f"symphron: no record covers {folder}; `symphron install --check` lists the records and "
        "the directories each is in force in."
    )
