"""The person's configuration: the `[[record]]` tables of `config.toml`, and the two questions the
delivery hooks and `record status` ask of them — which record serves a session, and whether a
directory is in any record's scope. One owner, so the three agree; no other module parses the
file."""

from __future__ import annotations

import datetime as dt
import re
import tomllib
from pathlib import Path

from ..extraction import chat_sources
from ..reading import replace_file
from .ledgers import Ledgers
from .paths import real

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


class Record(dict):
    """One declared record; `in_force(day)` answers whether its end date is on or after `day`."""

    def in_force(self, day: dt.date) -> bool:
        return self["until"] >= day


class ConfigFault(Exception):
    """The person's configuration cannot be used as it is."""

    def __init__(self, message="", *, impact=None, fix=None):
        super().__init__(message)
        self.impact = impact
        self.fix = fix


def path_of(home: Path) -> Path:
    return home / "config.toml"


def _absolute(value, name: str, field: str) -> Path:
    if not (isinstance(value, str) and value):
        raise ConfigFault(f"record {name!r} needs `{field}`, a path")
    try:
        expanded = Path(value).expanduser()
    except (ValueError, RuntimeError) as error:
        raise ConfigFault(
            f"record {name!r} has a `{field}` that is not a valid path ({error})"
        ) from None
    if not expanded.is_absolute():
        raise ConfigFault(
            f"record {name!r} has a `{field}` that is not an absolute path: {value!r}"
        )
    try:
        return real(value)
    except (ValueError, RuntimeError) as error:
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


def _keepends(text: str) -> list[str]:
    """Lines split only at `\n`, each keeping its line break, so TOML's other line-break code
    points inside strings and comments stay in their line."""
    return re.findall(r"[^\n]*\n|[^\n]+", text)


def _lines(text: str) -> list[str]:
    return [line.removesuffix("\n").removesuffix("\r") for line in _keepends(text)]


def _structural_lines(text: str) -> list[bool]:
    """For each line, whether it begins outside a TOML multi-line string and outside brackets,
    so a scanner sees only lines that can hold a table header or a top-level key."""
    structural: list[bool] = []
    string: str | None = None
    depth = 0
    for line in _lines(text):
        structural.append(string is None and depth == 0)
        index = 0
        while index < len(line):
            char = line[index]
            if string is not None:
                if string == '"""' and char == "\\":
                    index += 2
                elif line.startswith(string, index):
                    string, index = None, index + 3
                else:
                    index += 1
                continue
            if char == "#":
                break
            if line.startswith(('"""', "'''"), index):
                string, index = line[index : index + 3], index + 3
            elif char in "\"'":
                end = index + 1
                while end < len(line):
                    if char == '"' and line[end] == "\\":
                        end += 2
                        continue
                    if line[end] == char:
                        end += 1
                        break
                    end += 1
                index = end
            else:
                if char == "[":
                    depth += 1
                elif char == "]":
                    depth = max(0, depth - 1)
                index += 1
    return structural


def _inline_record(text: str) -> bool:
    """Whether the text declares `record` as an inline array instead of [[record]] tables."""
    top = True
    for line, structural in zip(_lines(text), _structural_lines(text), strict=True):
        if not structural:
            continue
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("["):
            top = False
        elif top and re.match(r"""^(?:record|"record"|'record')\s*=""", stripped):
            return True
    return False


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
    if _inline_record(text):
        raise ConfigFault(
            f"{path}: `record` must be written as [[record]] tables, not an inline array"
        )
    found, served, ledgers_of, scopes_of = [], {}, {}, []
    conversed: dict[str, str] = {}
    chatted: dict[str, str] = {}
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
        chats = table.get("chats")
        if chats is not None and not (
            isinstance(chats, list)
            and all(isinstance(c, str) and all(c.partition(":")) for c in chats)
        ):
            raise ConfigFault(
                f"record {name!r} has a `chats` that is not a list of `<source>:<chat id>` "
                f"(found {chats!r})"
            )
        for chat in chats or ():
            if chat.partition(":")[0] not in chat_sources():
                raise ConfigFault(
                    f"record {name!r} names the chat {chat!r}; the sources whose chats can be "
                    f"served are {', '.join(chat_sources())}"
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
        record = Record(
            {
                "name": name,
                "body": _absolute(table.get("body"), name, "body"),
                "scope": [_absolute(root, name, "scope") for root in scope or ()],
                "sessions": sessions or [],
                "conversations": conversations or [],
                "chats": chats or [],
                "budget": budget,
                "until": _day(table.get("until"), name),
                "ledgers": Ledgers(
                    _absolute(table["ledgers"], name, "ledgers")
                    if "ledgers" in table
                    else home.absolute() / "records" / name
                ),
            }
        )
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
        if record.in_force(today):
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
            for chat in record["chats"]:
                if chatted.setdefault(chat, name) != name:
                    raise ConfigFault(
                        f"chat {chat} is listed by records {chatted[chat]!r} and {name!r}, both in "
                        "force"
                    )
        found.append(record)
    return found


def folder_of(cwd) -> Path | None:
    """The working directory a payload names, with its symbolic links resolved, so that `/tmp` and
    `/private/tmp` are the one place they are; None when the payload names none or a directory
    this host cannot represent."""
    if not (isinstance(cwd, str) and cwd):
        return None
    try:
        return real(cwd)
    except ValueError, RuntimeError:
        return None


def covers(record: dict, folder: Path) -> bool:
    return any(folder == root or root in folder.parents for root in record["scope"])


def serving(
    records: list[dict], session: str, cwd, today: dt.date, conversation: str | None = None
) -> dict | None:
    """The record that serves this session: one whose scope holds the working directory, or one
    that names the session while declaring no scope; narrowed, when a record names sessions or
    conversations, to a session whose id or whose conversation id it lists; and only before the
    record's end date. Of two that qualify, the one that names the session serves it: its id says
    more than its directory. Two that both name it are a fault, never a choice: only one of them
    may put its words in front of the session, and the order of the tables would decide it
    invisibly."""
    found = [record for record in records if _serves(record, session, cwd, today, conversation)]
    naming = [record for record in found if record["sessions"] or record["conversations"]]
    found = naming or found
    if len(found) > 1:
        names = " and ".join(repr(record["name"]) for record in found)
        raise ConfigFault(
            f"session {session} is served by records {names}, each through its `sessions`, its "
            "`conversations` or its `scope`, and two records never serve one session"
        )
    return found[0] if found else None


def _serves(record: dict, session: str, cwd, today: dt.date, conversation: str | None) -> bool:
    if not record.in_force(today):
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


_KEY = r"""(?:record|"record"|'record')"""
_END_LINE = re.compile(
    r"""^(?P<lead>\s*(?:until|"until"|'until')\s*=\s*)(?P<value>.+?)(?P<trail>\s*(?:#.*)?)$"""
)
_TABLE_HEAD = re.compile(rf"^\s*\[\[?\s*{_KEY}\s*\]\]?\s*(?:#.*)?$")
_NAME_LINE = re.compile(r"""^\s*(?:name|"name"|'name')\s*=\s*(?P<value>.+?)\s*(?:#.*)?$""")


def _end_line(text: str, name: str) -> tuple[int, re.Match[str]] | None:
    """The `until` line of the `[[record]]` table named `name`, as a line number and its parts;
    None when no name line or no `until` line of that table can be rewritten as it stands. The
    two may come in either order, so the name decides the table only when the table ends."""
    inside, matched, found = False, None, None
    for index, (line, structural) in enumerate(
        zip(_lines(text), _structural_lines(text), strict=True)
    ):
        if not structural:
            continue
        head = _TABLE_HEAD.match(line)
        if inside and (head or re.match(r"^\s*\[", line)):
            if matched and found is not None:
                return found
            inside, matched, found = False, None, None
        if head:
            inside, matched, found = True, None, None
            continue
        if not inside:
            continue
        key = _NAME_LINE.match(line)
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
    if end < today:
        raise ConfigFault(
            f"the new end date {end} has passed; give a date of {today} or later, or the record "
            "stays expired"
        )
    located = _end_line(text, name)
    if located is None:
        raise ConfigFault(f"no record is named {name!r} in {path}")
    index, match = located
    lines = _keepends(text)
    lines[index] = f'{match.group("lead")}"{end.isoformat()}"{match.group("trail")}'
    if not lines[index].endswith("\n"):
        lines[index] += "\n"
    written = "".join(lines)
    records(home, today, written)
    try:
        replace_file(path, written.encode("utf-8"))
    except OSError as error:
        raise ConfigFault(f"the new end date cannot be written ({error})") from None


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
