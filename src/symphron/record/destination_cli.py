"""The `symphron destination` command line: record where an own typed message stands and list
those that still have no destination."""

from __future__ import annotations

import sys
from pathlib import Path

from symphron import reading, screen
from symphron.screen import Field, Result, parse_flags

from .config import ConfigFault
from .destinations import DestinationFault, listing, set_destination
from .items import BodyFault
from .paths import local_stamp
from .record import LedgerBusy, LedgerFault
from .rows import moment
from .state import StateFault

DESTINATION_USAGE = (
    "       symphron destination set --record NAME --message ID (--item ITEM | --none REASON) "
    "--agent AGENT --session ID [--json]\n"
    "       symphron destination list [--record NAME] [--limit N] [--json]\n"
)


def command(argv: list[str], home: Path, out=None) -> int:
    """`symphron destination set`: record where one of the person's own typed messages stands in
    the body, or that it is not a request with a reason code. `symphron destination list`: apply
    the acknowledgement rule and report the own typed messages that still have no destination,
    oldest first."""
    usage = (
        "usage: symphron destination set --record NAME --message ID (--item ITEM | --none REASON) "
        "--agent AGENT --session ID [--json]\n"
        "       symphron destination list [--record NAME] [--limit N] [--json]"
    )
    out = sys.stdout if out is None else out
    as_json = screen.asks_json(
        argv,
        {"--record", "--message", "--item", "--none", "--agent", "--session", "--limit"},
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
        if not (raw.isascii() and raw.isdigit()) or int(raw) < 1:
            return screen.refuse_usage(name, argv, usage, as_json=as_json, out=out)
        limit = int(raw)
    from .registry import in_force, in_force_records

    record_name = fields.get("--record")
    try:
        if record_name is not None:
            declared = [in_force(home, record_name)]
        else:
            declared = in_force_records(home)
    except ConfigFault as fault:
        impact = "no destination was recorded" if sub == "set" else "no listing was produced"
        return screen.refuse_fault(name, fault, impact, as_json=as_json, out=out)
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
        StateFault,
        UnicodeEncodeError,
    ) as fault:
        impact = "no destination was recorded" if sub == "set" else "no listing was produced"
        return screen.refuse_fault(name, fault, impact, as_json=as_json, out=out)
    return screen.emit(result, as_json=as_json, out=out)
