"""The person's configuration: the `[[record]]` tables of `config.toml`, and the two questions the
delivery hooks and `record status` ask of them — which record serves a session, and whether a
directory is in any record's scope. One owner, so the three agree; no other module parses the
file."""

from __future__ import annotations

import datetime as dt
import fcntl
import os
import re
import tomllib
from pathlib import Path

from ..reading import replace_file

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


class ConfigFault(Exception):
    """The person's configuration cannot be used as it is."""


def path_of(home: Path) -> Path:
    return home / "config.toml"


def real(value: str) -> Path:
    """An absolute path with its symbolic links resolved and its letter case as the disk spells
    it, so that two spellings of one place compare and contain alike."""
    resolved = Path(os.path.realpath(Path(value).expanduser()))
    try:
        handle = os.open(resolved, os.O_RDONLY)
    except OSError:
        return resolved
    try:
        if hasattr(fcntl, "F_GETPATH"):
            spelled = fcntl.fcntl(handle, fcntl.F_GETPATH, bytes(1024)).rstrip(b"\0")
            if spelled:
                return Path(os.fsdecode(spelled))
    except OSError:
        pass
    finally:
        os.close(handle)
    return resolved


def _absolute(value, name: str, field: str) -> Path:
    if not (isinstance(value, str) and value):
        raise ConfigFault(f"record {name!r} needs `{field}`, a path")
    expanded = Path(value).expanduser()
    if not expanded.is_absolute():
        raise ConfigFault(
            f"record {name!r} has a `{field}` that is not an absolute path: {value!r}"
        )
    try:
        return real(value)
    except ValueError as error:
        raise ConfigFault(
            f"record {name!r} has a `{field}` that is not a valid path ({error})"
        ) from None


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


def records(home: Path, today: dt.date, text: str | None = None) -> list[dict]:
    """Every record the configuration declares, checked. A file that cannot be read or parsed, a
    record missing a name, an absolute body, a scope or an end date, two records sharing a name,
    ledgers or overlapping scopes, or one session listed by two records in force: each is a fault,
    and the caller shows it rather than guessing. `text` checks a configuration about to be written
    in place of the file, so a write is refused before it happens."""
    path = path_of(home)
    if text is None:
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
    conversed: dict[str, str] = {}
    for table in tables:
        name = table.get("name")
        if not (isinstance(name, str) and NAME.fullmatch(name)):
            raise ConfigFault(
                f"{path}: a record needs `name`, a plain name of letters, digits, '.', '_' or '-' "
                f"(found {name!r})"
            )
        if any(record["name"].casefold() == name.casefold() for record in found):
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
        conversations = table.get("conversations")
        if conversations is not None and not (
            isinstance(conversations, list)
            and all(isinstance(c, str) and NAME.fullmatch(c) for c in conversations)
        ):
            raise ConfigFault(
                f"record {name!r} has a `conversations` that is not a list of conversation ids "
                f"(found {conversations!r})"
            )
        scope = table.get("scope")
        if scope is not None and not (
            isinstance(scope, list) and scope and all(isinstance(s, str) and s for s in scope)
        ):
            raise ConfigFault(
                f"record {name!r} has a `scope` that is not a list of directories (found {scope!r})"
            )
        if not scope and not sessions and not conversations:
            raise ConfigFault(
                f"record {name!r} needs `scope`, one or more absolute directories a session works "
                "in, or `sessions` or `conversations`, the ids it serves"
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
            "conversations": conversations or [],
            "budget": budget,
            "until": _day(table.get("until"), name),
            "ledgers": _absolute(table["ledgers"], name, "ledgers")
            if "ledgers" in table
            else home.absolute() / "records" / name,
        }
        # the default ledgers path can itself pass through a symlink, so both spellings
        # are compared as the disk resolves them
        held = str(real(record["ledgers"])).casefold()
        shared = ledgers_of.setdefault(held, name)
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
            for conversation in record["conversations"]:
                if conversed.setdefault(conversation, name) != name:
                    raise ConfigFault(
                        f"conversation {conversation} is listed by records "
                        f"{conversed[conversation]!r} and {name!r}, both in force"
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
    `/private/tmp` are the one place they are; None when the payload names none or a directory
    this host cannot represent."""
    if not (isinstance(cwd, str) and cwd):
        return None
    try:
        return real(cwd)
    except ValueError:
        return None


def covers(record: dict, folder: Path) -> bool:
    return any(folder == root or root in folder.parents for root in record["scope"])


def serving(
    records: list[dict], session: str, cwd, today: dt.date, conversation: str | None = None
) -> dict | None:
    """The record that serves this session: one whose scope holds the working directory, or one
    that names the session while declaring no scope; narrowed, when a record names sessions or
    conversations, to a session whose id or whose conversation id it lists; and only before the
    record's end date. Two records qualifying is a fault, never a choice: only one of them may put
    its words in front of the session, and nothing in the file says which, so the order of its
    tables would decide it invisibly."""
    found = [record for record in records if _serves(record, session, cwd, today, conversation)]
    if len(found) > 1:
        names = " and ".join(repr(record["name"]) for record in found)
        raise ConfigFault(
            f"session {session} is served by records {names}, each through its `sessions`, its "
            "`conversations` or its `scope`, and two records never serve one session"
        )
    return found[0] if found else None


def _serves(record: dict, session: str, cwd, today: dt.date, conversation: str | None) -> bool:
    if record["until"] < today:
        return False
    names = record["sessions"] or record["conversations"]
    named = session in record["sessions"] or (
        conversation is not None and conversation in record["conversations"]
    )
    if names and not named:
        return False
    if not record["scope"]:
        return named
    folder = folder_of(cwd)
    return folder is not None and covers(record, folder)


_END_LINE = re.compile(r"^(?P<lead>\s*until\s*=\s*)(?P<value>.+?)(?P<trail>\s*(?:#.*)?)$")
_TABLE_HEAD = re.compile(r"^\s*\[\[?\s*record\s*\]\]?\s*(?:#.*)?$")


def _end_line(text: str, name: str) -> tuple[int, re.Match[str]] | None:
    """The `until` line of the `[[record]]` table named `name`, as a line number and its parts;
    None when no name line or no `until` line of that table can be rewritten as it stands. The
    two may come in either order, so the name decides the table only when the table ends."""
    inside, matched, found = False, None, None
    for index, line in enumerate(text.splitlines()):
        if _TABLE_HEAD.match(line):
            if inside and matched and found is not None:
                return found
            inside, matched, found = True, None, None
            continue
        if not inside:
            continue
        if re.match(r"^\s*\[", line):
            inside = False
            continue
        key = re.match(r"^\s*name\s*=\s*(?P<value>.+?)\s*(?:#.*)?$", line)
        if key:
            matched = key.group("value").strip("'\"") == name
            continue
        if (match := _END_LINE.match(line)) is not None:
            found = index, match
    return found if inside and matched and found is not None else None


def extend(home: Path, name: str, until: str, today: dt.date) -> None:
    """Write a new end date into the one `[[record]]` table named `name`, keeping every other line
    as it is, then check the file again as a whole, so a new date that would make two records
    overlap or put one session under two records in force is refused and the file is left as it
    was. Only a record already declared is extended; a new one is `record init`'s to declare."""
    path = path_of(home)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ConfigFault(f"no record is declared in {path}") from None
    except (OSError, UnicodeDecodeError) as error:
        raise ConfigFault(f"{path} cannot be read ({error})") from None
    end = _day(until, name)
    if end <= today:
        raise ConfigFault(
            f"the new end date {end} has passed; give a date after {today}, or the record stays "
            "expired"
        )
    located = _end_line(text, name)
    if located is None:
        raise ConfigFault(f"no record is named {name!r} in {path}")
    index, match = located
    lines = text.splitlines(keepends=True)
    lines[index] = f'{match.group("lead")}"{end.isoformat()}"{match.group("trail")}'
    if not lines[index].endswith("\n"):
        lines[index] += "\n"
    written = "".join(lines)
    records(home, today, written)
    try:
        replace_file(path, written.encode("utf-8"))
    except OSError as error:
        raise ConfigFault(f"the new end date cannot be written ({error})") from None


class JudgeFault(Exception):
    """The configuration's `[judge]` table cannot be used."""


def judge(home: Path) -> dict | None:
    """The judge sidecar the configuration names, or None when it names none. A malformed table
    is a fault of its own: the hook still updates the ledgers and records an abstention for it."""
    path = path_of(home)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as error:
        raise JudgeFault(f"{path} cannot be read ({error})") from None
    try:
        table = tomllib.loads(text).get("judge")
    except tomllib.TOMLDecodeError as error:
        raise JudgeFault(f"{path} is not valid TOML ({error})") from None
    if table is None:
        return None
    if not isinstance(table, dict):
        raise JudgeFault(f"{path}: `judge` must be a [judge] table")
    command = table.get("command")
    if not (isinstance(command, str) and command and Path(command).expanduser().is_absolute()):
        raise JudgeFault(f"{path}: `[judge]` needs `command`, an absolute path (found {command!r})")
    args = table.get("args", [])
    if not (isinstance(args, list) and all(isinstance(a, str) for a in args)):
        raise JudgeFault(f"{path}: `[judge] args` must be a list of strings (found {args!r})")
    timeout = table.get("timeout_seconds")
    if timeout is not None and not (
        isinstance(timeout, (int, float)) and not isinstance(timeout, bool) and timeout > 0
    ):
        raise JudgeFault(
            f"{path}: `[judge] timeout_seconds` must be a positive number (found {timeout!r})"
        )
    return {
        "command": Path(command).expanduser(),
        "args": list(args),
        "timeout_seconds": float(timeout) if timeout is not None else None,
    }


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
