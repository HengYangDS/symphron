"""Destinations: where each of the person's own typed messages stands in the record — an item of
the body, or not a request with a reason code — and the acknowledgement rule that writes the
obvious ones at the end of a turn."""

from __future__ import annotations

import datetime as dt
import errno
import json
import os
import tempfile
import unicodedata
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING

from symphron import reading, screen
from symphron.screen import Field, Problem, Result, parse_flags

from .config import ConfigFault, records
from .items import BodyFault, ItemFault, load, require_ledger
from .paths import local_minute, local_stamp
from .record import LedgerBusy, LedgerFault, append, conventions, entries
from .rows import moment

if TYPE_CHECKING:
    from .ledgers import Ledgers

DESTINATION_USAGE = (
    "       symphron destination set --record NAME --message ID (--item ITEM | --none REASON) "
    "--agent AGENT --session ID [--json]\n"
    "       symphron destination list [--record NAME] [--limit N] [--json]\n"
)


class DestinationFault(Exception):
    """A destination that cannot be recorded: the message, item or reason it names is not there."""


def needs_destination(word: dict) -> bool:
    """Only the person's own typed messages need a destination; control answers and relayed or
    pending-origin words do not."""
    return word.get("source") == "own" and "control" not in word


def _identity(entry: object) -> tuple[str, str] | None:
    if not isinstance(entry, dict):
        return None
    mid, digest = entry.get("message_id"), entry.get("sha256")
    return (mid, digest) if isinstance(mid, str) and isinstance(digest, str) else None


def _to_valid(to: object) -> bool:
    """Whether a destination's `to` names one item or one of the conventions' reason codes."""
    if not isinstance(to, dict) or len(to) != 1:
        return False
    if "item" in to:
        return isinstance(to["item"], str) and bool(to["item"])
    return "none" in to and to["none"] in conventions()["destinations"]["reasons"]


def latest(entries_: Iterable[object]) -> dict[tuple[str, str], dict]:
    """The entry in force for each message: the last well-formed entry for its id and text hash.
    An entry that is not a destination, or names no valid destination, is skipped rather than
    refused."""
    found: dict[tuple[str, str], dict] = {}
    for entry in entries_:
        pair = _identity(entry)
        if (
            pair is not None
            and isinstance(entry, dict)
            and entry.get("kind") == "destination"
            and _to_valid(entry.get("to"))
        ):
            found[pair] = entry
    return found


def _destination(word: dict, have: dict) -> dict | None:
    pair = _identity(word)
    return have.get(pair) if pair is not None else None


def _own_words(ledgers: Ledgers, *, words: Iterable[dict] | None = None) -> list[tuple[int, dict]]:
    """The person's own typed words, each message once at its first index."""
    seen: set[tuple[str, str]] = set()
    out = []
    gone = ledgers.withdrawn()
    rows = entries(ledgers.words) if words is None else words
    for index, word in enumerate(rows):
        if not isinstance(word, dict) or not needs_destination(word):
            continue
        if ("words", word.get("message_id")) in gone:
            continue
        pair = _identity(word)
        if pair is None:
            raise DestinationFault(
                f"a typed message of the person has no message_id and sha256: {word!r}"
            )
        if pair in seen:
            continue
        seen.add(pair)
        out.append((index, word))
    return out


def undestined(ledgers: Ledgers, *, words: Iterable[dict] | None = None) -> list[tuple[int, dict]]:
    """The person's own typed words with no destination, oldest first by their time, with their
    ledger index."""
    have = latest(entries(ledgers.destinations))
    found = [
        (index, word)
        for index, word in _own_words(ledgers, words=words)
        if _destination(word, have) is None
    ]
    return sorted(
        found,
        key=lambda pair: (
            moment(pair[1].get("timestamp"), "a word", LedgerFault),
            pair[0],
        ),
    )


def decided(text: object) -> str | None:
    """The reason code the acknowledgement rule gives `text`, or None. Whitespace and
    punctuation are dropped before the comparison, so 「继续推进。」 is the listed 「继续推进」."""
    if not isinstance(text, str):
        return None
    rules = conventions()["destinations"]
    folded = "".join(
        ch for ch in text if not ch.isspace() and not unicodedata.category(ch).startswith("P")
    ).casefold()
    if not folded or len(folded) > rules["acknowledgement_max_length"]:
        return None
    return (
        "acknowledgement"
        if folded in {w.casefold() for w in rules["acknowledgement_words"]}
        else None
    )


def mark(ledgers: Ledgers) -> None:
    """Mark the record as having destinations enabled, once: the words held now are older than
    the mark, and messages stored later count as new. The mark is written whole and moved into
    place beside the ledger, so a reader sees it complete or not at all."""
    path = ledgers.destination_mark
    if path.exists():
        try:
            kept = reading.loads(path.read_text(encoding="utf-8"))
            value = kept.get("after") if isinstance(kept, dict) else None
        except OSError, ValueError:
            value = None
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return
    ledgers.folder.mkdir(parents=True, exist_ok=True)
    content = (json.dumps({"after": len(list(entries(ledgers.words)))}) + "\n").encode("utf-8")
    if path.exists():
        reading.replace_file(path, content)
        return
    descriptor, scratch = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=ledgers.folder
    )
    scratch_path = Path(scratch)
    try:
        with os.fdopen(descriptor, "wb") as out:
            out.write(content)
            out.flush()
            os.fsync(out.fileno())
        os.chmod(scratch_path, 0o600)
        try:
            os.link(scratch_path, path)
        except FileExistsError:
            return
        except OSError as error:
            if error.errno not in (errno.EPERM, errno.EXDEV, errno.ENOTSUP, errno.EOPNOTSUPP):
                raise
            # no hard links here: create the mark empty and write it in one exclusive open
            try:
                exclusive = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError:
                return
            with os.fdopen(exclusive, "wb") as out:
                out.write(content)
                out.flush()
                os.fsync(out.fileno())
    finally:
        scratch_path.unlink(missing_ok=True)


def _after(ledgers: Ledgers, count: int) -> int:
    """The number of words the mark says are older than it. A mark that cannot be read is a fault
    naming it, not a reason to count every message as old."""
    path = ledgers.destination_mark
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return count
    except (OSError, UnicodeDecodeError) as error:
        raise DestinationFault(f"the destination mark {path} cannot be read ({error})") from None
    try:
        kept = reading.loads(text)
    except ValueError as error:
        raise DestinationFault(f"the destination mark {path} cannot be read ({error})") from None
    value = kept.get("after") if isinstance(kept, dict) else None
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    raise DestinationFault(f"the destination mark {path} cannot be read (no `after` count)")


def awaiting(ledgers: Ledgers, *, words: Iterable[dict] | None = None) -> tuple[list[dict], int]:
    """The undestined own typed messages stored after the mark, and the count of those before it."""
    rows = list(entries(ledgers.words)) if words is None else list(words)
    after = _after(ledgers, len(rows))
    fresh, older = [], 0
    for index, word in undestined(ledgers, words=rows):
        if index >= after:
            fresh.append(word)
        else:
            older += 1
    return fresh, older


def _rule_entry(word: dict, reason: str, version: int, now: str) -> dict:
    return {
        "kind": "destination",
        "message_id": word["message_id"],
        "sha256": word["sha256"],
        "to": {"none": reason},
        "by": {"rule": reason, "version": version},
        "at": now,
    }


def applied(ledgers: Ledgers, now: str) -> int:
    """Apply the acknowledgement rule under the ledger lock to every own typed message without a
    destination; return how many entries it appended."""
    rules = conventions()["destinations"]

    def prepare(committed: list) -> list[dict]:
        have = latest(committed)
        batch = []
        for _, word in _own_words(ledgers):
            if _destination(word, have) is not None:
                continue
            reason = decided(word.get("text"))
            if reason is not None:
                batch.append(_rule_entry(word, reason, rules["rule_version"], now))
        return batch

    return append(
        ledgers.destinations, prepare=prepare, wait=conventions()["ledger"]["lock_wait_seconds"]
    )[0]


def counts(ledgers: Ledgers) -> dict:
    """Destination counts over the person's own typed messages."""
    have = latest(entries(ledgers.destinations))
    destined = rule = missing = 0
    for _, word in _own_words(ledgers):
        entry = _destination(word, have)
        if entry is None:
            missing += 1
            continue
        destined += 1
        writer = entry.get("by")
        if isinstance(writer, dict) and "rule" in writer:
            rule += 1
    return {"destined": destined, "undestined": missing, "rule": rule}


def set_destination(
    ledgers: Ledgers,
    body_path: Path,
    *,
    message: str,
    item: str | None,
    none: str | None,
    agent: str,
    session: str,
    now: str,
) -> dict:
    """Validate and append one agent-written destination; return the entry."""
    if not (isinstance(agent, str) and agent) or not (isinstance(session, str) and session):
        raise DestinationFault("a destination needs a non-empty agent and session")
    if (item is None) == (none is None):
        raise DestinationFault("a destination needs exactly one of an item and a reason code")
    if none is not None:
        reasons = conventions()["destinations"]["reasons"]
        if none not in reasons:
            raise DestinationFault(
                f"reason {none!r} is not one of the conventions' reasons: {', '.join(reasons)}"
            )
    gone = ledgers.withdrawn()
    named = [
        word
        for word in entries(ledgers.words)
        if isinstance(word, dict)
        and word.get("message_id") == message
        and ("words", message) not in gone
    ]
    own = [word for word in named if needs_destination(word)]
    if not named:
        raise DestinationFault(f"no message {message!r} is in the words ledger")
    if not own:
        raise DestinationFault(f"message {message!r} is not one of the person's own typed messages")
    if len({word.get("sha256") for word in own}) > 1:
        raise DestinationFault(f"message {message!r} has more than one text in the words ledger")
    if not isinstance(own[0].get("sha256"), str):
        raise DestinationFault(f"message {message!r} has no text hash in the words ledger")
    if item is not None:
        try:
            require_ledger(ledgers)
            stored = load(ledgers)
        except ItemFault as error:
            raise DestinationFault(str(error)) from None
        except (LedgerFault, OSError) as error:
            raise DestinationFault(f"the items ledger cannot be read ({error})") from None
        if item not in stored:
            raise DestinationFault(f"item {item!r} is not in the items ledger")
    entry = {
        "kind": "destination",
        "message_id": message,
        "sha256": own[0]["sha256"],
        "to": {"item": item} if item is not None else {"none": none},
        "by": {"agent": agent, "session": session},
        "at": now,
    }
    mark(ledgers)
    append(ledgers.destinations, [entry], wait=conventions()["ledger"]["lock_wait_seconds"])
    return entry


def listing(ledgers: Ledgers, now: str) -> list[dict]:
    """Apply the acknowledgement rule, then return the own typed messages that still have no
    destination, oldest first."""
    mark(ledgers)
    applied(ledgers, now)
    return [word for _, word in undestined(ledgers)]


def _excerpt(text: object, limit: int) -> str:
    if not isinstance(text, str):
        return ""
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[:limit] + " […]"


def section(
    ledgers: Ledgers,
    name: str,
    *,
    agent: str,
    session: str,
    words: Iterable[dict] | None = None,
    told: Iterable[str] | None = None,
) -> tuple[list[str], list[str]]:
    """The lines on the person's own typed messages that still have no destination, and the ids the
    session has been told of. Only what was typed in the session is quoted. For a session that was
    told of some, only its other messages are listed; otherwise the rest of the record's count."""
    fresh, others = awaiting(ledgers, words=words)
    mine = [word for word in fresh if word.get("session") == session]
    if told is None:
        others += len(fresh) - len(mine)
    else:
        before = set(told)
        mine, others = [word for word in mine if word["message_id"] not in before], 0
    rules = conventions()["destinations"]
    listed = mine[-rules["projection_limit"] :]
    others += len(mine) - len(listed)
    known = [*(told or ()), *(word["message_id"] for word in listed)]
    lines = []
    if listed:
        lines.append(
            f"Each needs one: `symphron destination set --record {name} --agent {agent} --session "
            f"{session} --message ID` with `--item ITEM` or `--none {'|'.join(rules['reasons'])}`."
        )
        lines += [
            f"- {word['message_id']} {local_minute(word.get('timestamp'))} "
            f"{_excerpt(word.get('text'), rules['excerpt_limit'])}"
            for word in listed
        ]
    if others:
        noun, verb = ("message", "has") if others == 1 else ("messages", "have")
        more = "more " if listed else ""
        lines.append(
            f"{others} {more}{noun} {verb} none: `symphron destination list --record {name}`."
        )
    return ["## No destination yet", *lines] if lines else [], known


def command(argv: list[str], home: Path, as_json: bool, out) -> int:
    """`symphron destination set`: record where one of the person's own typed messages stands in
    the body, or that it is not a request with a reason code. `symphron destination list`: apply
    the acknowledgement rule and report the own typed messages that still have no destination,
    oldest first."""
    usage = (
        "usage: symphron destination set --record NAME --message ID (--item ITEM | --none REASON) "
        "--agent AGENT --session ID [--json]\n"
        "       symphron destination list [--record NAME] [--limit N] [--json]"
    )
    if not argv or argv[0] not in ("set", "list"):
        return screen.refuse_usage("symphron destination", argv, usage, as_json=as_json, out=out)
    sub, args = argv[0], argv[1:]
    name = f"symphron destination {sub}"
    takes = {
        "set": ("--record", "--message", "--item", "--none", "--agent", "--session"),
        "list": ("--record", "--limit"),
    }[sub]
    parsed = parse_flags(args, flags=takes, switches=("--json",))
    if parsed is None:
        return screen.refuse_usage(name, argv, usage, as_json=as_json, out=out)
    fields, _, _ = parsed
    limit = None
    if sub == "set" and (
        ("--item" in fields) + ("--none" in fields) != 1
        or any(flag not in fields for flag in ("--record", "--message", "--agent", "--session"))
    ):
        return screen.refuse_usage(name, argv, usage, as_json=as_json, out=out)
    if "--limit" in fields:
        raw = fields["--limit"]
        if not (raw.isascii() and raw.isdigit()):
            return screen.refuse_usage(name, argv, usage, as_json=as_json, out=out)
        limit = int(raw)
    today = dt.date.today()
    try:
        declared = records(home, today)
    except ConfigFault as fault:
        return screen.refuse_fault(name, fault, "nothing changed", as_json=as_json, out=out)
    record_name = fields.get("--record")
    if record_name is not None:
        declared = [record for record in declared if record["name"] == record_name]
        if not declared:
            problem = Problem(
                title=f"no record named {record_name}",
                impact="nothing changed",
                fix="run `symphron record status` to see the declared records",
            )
            return screen.refuse(name, problem, exit_code=1, as_json=as_json, out=out)
        if not declared[0].in_force(today):
            expired = declared[0]["until"].isoformat()
            problem = Problem(
                title=f"record {record_name} expired on {expired}",
                impact="nothing changed",
                fix=f"run `symphron record extend --name {record_name} --until <YYYY-MM-DD>`",
            )
            return screen.refuse(name, problem, exit_code=1, as_json=as_json, out=out)
    else:
        declared = [record for record in declared if record.in_force(today)]
    now = reading.now_stamp()
    try:
        if sub == "set":
            record = declared[0]
            entry = set_destination(
                record["ledgers"],
                record["body"],
                message=fields["--message"],
                item=fields.get("--item"),
                none=fields.get("--none"),
                agent=fields["--agent"],
                session=fields["--session"],
                now=now,
            )
            to = entry["to"]
            where = to["item"] if "item" in to else f"none:{to['none']}"
            result = Result(
                command=name,
                reasons=(f"recorded {entry['message_id']} -> {where}",),
                keys=(("message_id", entry["message_id"]), ("to", to)),
            )
        else:
            messages = []
            for record in declared:
                for word in listing(record["ledgers"], now):
                    text = word.get("text")
                    flat = " ".join(text.split()) if isinstance(text, str) else ""
                    messages.append(
                        {
                            "message_id": word["message_id"],
                            "agent": word.get("agent"),
                            "timestamp": word.get("timestamp"),
                            "text": flat,
                        }
                    )
            messages.sort(key=lambda message: moment(message["timestamp"], "a word", LedgerFault))
            if not messages:
                result = Result(
                    command=name,
                    reasons=("no message is without a destination",),
                    keys=(("messages", []),),
                )
            else:
                if limit is not None:
                    messages = messages[:limit]
                message_fields = tuple(
                    Field(
                        message["message_id"],
                        f"({message['agent']}, {local_stamp(message['timestamp'])})",
                        (message["text"],),
                    )
                    for message in messages
                )
                result = Result(command=name, fields=message_fields, keys=(("messages", messages),))
    except (
        BodyFault,
        DestinationFault,
        LedgerBusy,
        LedgerFault,
        OSError,
        UnicodeEncodeError,
    ) as fault:
        impact = "no destination was recorded" if sub == "set" else "no listing was produced"
        return screen.refuse_fault(name, fault, impact, as_json=as_json, out=out)
    return screen.emit(result, as_json=as_json, out=out)
