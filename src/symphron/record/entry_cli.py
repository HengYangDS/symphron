"""The `symphron entry` command line: withdraw a stored words or question entry, so that every
reader ignores it while the ledgers keep it."""

from __future__ import annotations

import sys
from pathlib import Path

from symphron import screen
from symphron.screen import Field, Result, parse_flags

from .. import reading
from .config import ConfigFault
from .item_cli import _asks_json
from .item_write import writer
from .items import ItemFault
from .record import LedgerBusy, LedgerFault, RewrittenWords
from .registry import in_force
from .withdrawals import EntryFault, withdraw_entry

ENTRY_USAGE = (
    "       symphron entry withdraw --record NAME --ledger words|questions --message ID "
    "[--agent AGENT --session ID] [--json]\n"
)


def command(argv: list[str], home: Path, out=None) -> int:
    """`symphron entry withdraw`: append one withdrawal of a message's rows in the named ledger."""
    out = sys.stdout if out is None else out
    usage = (
        "usage: symphron entry withdraw --record NAME --ledger words|questions --message ID "
        "[--agent AGENT --session ID] [--json]"
    )
    as_json = _asks_json(argv, {"--record", "--ledger", "--message", "--agent", "--session"})
    if not argv or argv[0] != "withdraw":
        return screen.refuse_usage("symphron entry", argv, usage, as_json=as_json, out=out)
    name = "symphron entry withdraw"
    parsed = parse_flags(
        argv[1:],
        flags=("--record", "--ledger", "--message", "--agent", "--session"),
        switches=("--json",),
    )
    if parsed is None:
        return screen.refuse_usage(name, argv, usage, as_json=as_json, out=out)
    fields, _, chosen = parsed
    as_json = "--json" in chosen
    if any(not fields.get(flag) for flag in ("--record", "--ledger", "--message")):
        return screen.refuse_usage(name, argv, usage, as_json=as_json, out=out)
    try:
        record = in_force(home, fields["--record"])
        by = writer(fields.get("--agent"), fields.get("--session"))
        entry = withdraw_entry(
            record["ledgers"],
            fields["--ledger"],
            fields["--message"],
            by=by,
            now=reading.now_stamp(),
        )
    except (
        ConfigFault,
        ItemFault,
        EntryFault,
        LedgerFault,
        RewrittenWords,
        LedgerBusy,
        OSError,
        UnicodeEncodeError,
    ) as fault:
        return screen.refuse_fault(name, fault, "nothing was withdrawn", as_json=as_json, out=out)
    result = Result(
        command=name,
        fields=(Field("entry", f"{entry['ledger']} {entry['message_id']} withdrawn"),),
        keys=(("withdrawal", entry),),
    )
    return screen.emit(result, as_json=as_json, out=out)
