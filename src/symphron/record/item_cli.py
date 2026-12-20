"""The `symphron item` command line: parse flags, find the record in force, call the item command
and print the versions it wrote."""

from __future__ import annotations

import sys
from pathlib import Path

from .item_commands import (
    STAMP,
    ItemFault,
    add,
    change,
    list_items,
    read,
    set_state,
    split,
    withdraw,
)
from .item_fields import writer

ITEM_USAGE = (
    "       symphron item add --record NAME --id ID --level LEVEL [--state STATE] "
    "[--reading TEXT] [--field LABEL=VALUE]... [--applies PATTERN]... [--everywhere] "
    "[--agent AGENT --session ID]\n"
    "       symphron item change --record NAME --id ID [--level LEVEL] "
    "[--field LABEL=VALUE]... [--applies PATTERN]... [--everywhere] [--agent AGENT --session ID]\n"
    "       symphron item read --record NAME --id ID --text TEXT "
    "[--agent AGENT --session ID]\n"
    "       symphron item state --record NAME --id ID --state STATE "
    "[--agent AGENT --session ID]\n"
    "       symphron item withdraw --record NAME --id ID [--agent AGENT --session ID]\n"
    "       symphron item split --record NAME --id ID --into ID [--into ID]... "
    "[--agent AGENT --session ID]\n"
    "       symphron item list --record NAME\n"
)


def _entry_line(entry: dict) -> str:
    return f"{entry['id']} v{entry['version']} {entry['action']} ({entry['state']})"


def command(argv: list[str], home: Path, write) -> int:
    """`symphron item add|change|read|state|withdraw|split`: change one record's items ledger and
    rewrite its generated body."""
    import datetime as dt

    from symphron.record import ConfigFault, LedgerBusy, LedgerFault, RewrittenWords

    from .registry import in_force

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
    }
    if not argv or argv[0] not in takes:
        print(usage, file=sys.stderr)
        return 2
    action, argv = argv[0], argv[1:]
    fields: dict[str, str] = {}
    lists: dict[str, list[str]] = {flag: [] for flag in repeated.get(action, ())}
    chosen: set[str] = set()
    flags = (*takes[action], *lists)
    index = 0
    while index < len(argv):
        flag = argv[index]
        if flag in switches.get(action, ()):
            if flag in chosen:
                print(usage, file=sys.stderr)
                return 2
            chosen.add(flag)
            index += 1
            continue
        if flag not in flags or index + 1 >= len(argv):
            print(usage, file=sys.stderr)
            return 2
        if flag in lists:
            lists[flag].append(argv[index + 1])
        elif flag in fields:
            print(usage, file=sys.stderr)
            return 2
        else:
            fields[flag] = argv[index + 1]
        index += 2
    if any(not fields.get(flag) and not lists.get(flag) for flag in required[action]):
        print(usage, file=sys.stderr)
        return 2
    try:
        record = in_force(home, fields["--record"])
    except ConfigFault as fault:
        print(f"symphron item: {fault}", file=sys.stderr)
        return 1
    now = dt.datetime.now(dt.UTC).strftime(STAMP)
    ledgers, body = record["ledgers"], record["body"]
    try:
        if action == "list":
            lines = list_items(ledgers)
        else:
            ident = fields["--id"]
            by = writer(fields.get("--agent"), fields.get("--session"))
            applies = lists.get("--applies") or None
            everywhere = "--everywhere" in chosen
            if action == "add":
                done = add(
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
                lines = [_entry_line(done)]
            elif action == "change":
                done = change(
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
                lines = [_entry_line(done)]
            elif action == "read":
                result = read(ledgers, body, id=ident, text=fields["--text"], by=by, now=now)
                lines = [f"{ident} reading v{result['version']}"]
            elif action == "state":
                done = set_state(ledgers, body, id=ident, state=fields["--state"], by=by, now=now)
                lines = [_entry_line(done)]
            elif action == "withdraw":
                lines = [_entry_line(withdraw(ledgers, body, id=ident, by=by, now=now))]
            else:
                lines = [
                    _entry_line(entry)
                    for entry in split(
                        ledgers, body, id=ident, into=lists["--into"], by=by, now=now
                    )
                ]
    except (ItemFault, LedgerFault, RewrittenWords, LedgerBusy, OSError) as fault:
        print(f"symphron item: {fault}", file=sys.stderr)
        return 1
    write("\n".join(lines) + "\n")
    return 0
