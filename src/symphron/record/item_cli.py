"""The `symphron item` command line: parse flags, find the record in force, call the item command
and report the versions it wrote."""

from __future__ import annotations

import sys
from pathlib import Path

from symphron import screen
from symphron.screen import Field, Result, parse_flags

from .. import reading
from .config import ConfigFault
from .item_write import (
    add,
    change,
    list_items,
    read,
    set_state,
    show_item,
    split,
    withdraw,
    writer,
)
from .items import ItemFault
from .record import LedgerBusy, LedgerFault, RewrittenWords
from .registry import in_force

ITEM_USAGE = (
    "       symphron item add --record NAME --id ID --level LEVEL [--state STATE] "
    "[--reading TEXT] [--field LABEL=VALUE]... [--applies PATTERN]... [--everywhere] "
    "[--agent AGENT --session ID] [--json]\n"
    "       symphron item change --record NAME --id ID [--level LEVEL] "
    "[--field LABEL=VALUE]... [--applies PATTERN]... [--everywhere] [--agent AGENT --session ID] "
    "[--json]\n"
    "       symphron item read --record NAME --id ID --text TEXT "
    "[--agent AGENT --session ID] [--json]\n"
    "       symphron item state --record NAME --id ID --state STATE "
    "[--agent AGENT --session ID] [--json]\n"
    "       symphron item withdraw --record NAME --id ID [--agent AGENT --session ID] [--json]\n"
    "       symphron item split --record NAME --id ID --into ID [--into ID]... "
    "[--agent AGENT --session ID] [--json]\n"
    "       symphron item list --record NAME [--json]\n"
    "       symphron item show --record NAME --id ID [--json]\n"
)


def _entry_value(entry: dict) -> str:
    return f"{entry['id']} v{entry['version']} {entry['action']} ({entry['state']})"


def _asks_json(argv: list[str], value_flags: set[str]) -> bool:
    """Whether `--json` is given as a switch, not as the value of a flag before it."""
    index = 0
    while index < len(argv):
        if argv[index] == "--json":
            return True
        index += 2 if argv[index] in value_flags else 1
    return False


def command(argv: list[str], home: Path, out=None) -> int:
    """`symphron item add|change|read|state|withdraw|split`: change one record's items ledger and
    rewrite its generated body; `list` reports the items and `show` prints one whole."""
    out = sys.stdout if out is None else out
    usage = "usage: " + ITEM_USAGE.replace("\n       ", "\n").lstrip()
    takes = {
        "add": (
            "--record",
            "--id",
            "--level",
            "--state",
            "--reading",
            "--agent",
            "--session",
        ),
        "change": ("--record", "--id", "--level", "--agent", "--session"),
        "read": ("--record", "--id", "--text", "--agent", "--session"),
        "state": ("--record", "--id", "--state", "--agent", "--session"),
        "withdraw": ("--record", "--id", "--agent", "--session"),
        "split": ("--record", "--id", "--into", "--agent", "--session"),
        "list": ("--record",),
        "show": ("--record", "--id"),
    }
    switches = {"add": ("--everywhere",), "change": ("--everywhere",)}
    repeated = {
        "add": ("--field", "--applies"),
        "change": ("--field", "--applies"),
        "split": ("--into",),
    }
    required = {
        "add": ("--record", "--id", "--level"),
        "change": ("--record", "--id"),
        "read": ("--record", "--id", "--text"),
        "state": ("--record", "--id", "--state"),
        "withdraw": ("--record", "--id"),
        "split": ("--record", "--id", "--into"),
        "list": ("--record",),
        "show": ("--record", "--id"),
    }
    value_flags = {flag for action in takes for flag in takes[action]} | {
        flag for flags in repeated.values() for flag in flags
    }
    as_json = _asks_json(argv, value_flags)
    if not argv or argv[0] not in takes:
        return screen.refuse_usage("symphron item", argv, usage, as_json=as_json, out=out)
    action, args = argv[0], argv[1:]
    name = f"symphron item {action}"
    parsed = parse_flags(
        args,
        flags=takes[action],
        repeated=repeated.get(action, ()),
        switches=(*switches.get(action, ()), "--json"),
        dash_values=True,
    )
    if parsed is None:
        return screen.refuse_usage(name, argv, usage, as_json=as_json, out=out)
    fields, lists, chosen = parsed
    as_json = "--json" in chosen
    if any(not fields.get(flag) and not lists.get(flag) for flag in required[action]):
        return screen.refuse_usage(name, argv, usage, as_json=as_json, out=out)
    try:
        record = in_force(home, fields["--record"])
    except ConfigFault as fault:
        return screen.refuse_fault(name, fault, "nothing changed", as_json=as_json, out=out)
    now = reading.now_stamp()
    ledgers, body = record["ledgers"], record["body"]
    try:
        if action == "list":
            items = list_items(ledgers)
            item_fields = tuple(
                Field(
                    item["id"],
                    f"{item['level']} {item['state']}: "
                    f"{', '.join(item['applies']) if item['applies'] else 'everywhere'}",
                )
                for item in items
            )
            result = Result(command=name, fields=item_fields, keys=(("items", items),))
        elif action == "show":
            text = show_item(ledgers, body, fields["--id"])
            result = Result(command=name, reasons=tuple(text.split("\n")), keys=(("item", text),))
        else:
            ident = fields["--id"]
            by = writer(fields.get("--agent"), fields.get("--session"))
            applies = lists.get("--applies") or None
            everywhere = "--everywhere" in chosen
            if action == "add":
                entries = [
                    add(
                        ledgers,
                        body,
                        id=ident,
                        level=fields["--level"],
                        state=fields.get("--state", "active"),
                        fields=lists.get("--field", ()),
                        reading=fields.get("--reading"),
                        applies=applies,
                        everywhere=everywhere,
                        by=by,
                        now=now,
                    )
                ]
            elif action == "change":
                entries = [
                    change(
                        ledgers,
                        body,
                        id=ident,
                        level=fields.get("--level"),
                        fields=lists.get("--field", ()),
                        applies=applies,
                        everywhere=everywhere,
                        by=by,
                        now=now,
                    )
                ]
            elif action == "read":
                done = read(ledgers, body, id=ident, text=fields["--text"], by=by, now=now)
                result = Result(
                    command=name,
                    reasons=(f"{ident} reading v{done['version']}",),
                    keys=(
                        ("id", ident),
                        ("version", done["version"]),
                        ("text", done["text"]),
                    ),
                )
                return screen.emit(result, as_json=as_json, out=out)
            elif action == "state":
                entries = [
                    set_state(ledgers, body, id=ident, state=fields["--state"], by=by, now=now)
                ]
            elif action == "withdraw":
                entries = [withdraw(ledgers, body, id=ident, by=by, now=now)]
            else:
                entries = list(split(ledgers, body, id=ident, into=lists["--into"], by=by, now=now))
            result = Result(
                command=name,
                fields=tuple(Field("item", _entry_value(entry)) for entry in entries),
                keys=(("items", entries),),
            )
    except (
        ItemFault,
        LedgerFault,
        RewrittenWords,
        LedgerBusy,
        OSError,
        UnicodeEncodeError,
    ) as fault:
        impact = {
            "list": "no listing was produced",
            "show": "nothing was printed",
            "read": "no reading was recorded",
        }.get(action, "no item was changed")
        return screen.refuse_fault(name, fault, impact, as_json=as_json, out=out)
    return screen.emit(result, as_json=as_json, out=out)
