"""Withdrawals: an append-only record that a stored words or question message is ignored by
every reader, while its rows stay in their ledger."""

from __future__ import annotations

from .record import append, entries
from .rows import (
    WITHDRAWAL_LEDGERS,
    WITHDRAWAL_ROW,
    StateFault,
    check_row,
    checked_rows,
    writer_ok,
)


class EntryFault(Exception):
    """A withdrawal the record cannot accept."""


def withdrawn(ledgers) -> set[tuple[str, str]]:
    """The (ledger, message id) pairs the withdrawals ledger records; a malformed line is a
    fault."""
    return {
        (row["ledger"], row["message_id"])
        for row in checked_rows(list(entries(ledgers.withdrawals)), WITHDRAWAL_ROW, StateFault)
    }


def withdraw_entry(ledgers, ledger: str, message: str, *, by: dict, now: str) -> dict:
    """Append one withdrawal covering every row `message` has in `ledger`; refuse another ledger,
    a message the ledger does not hold, one already withdrawn and a malformed writer."""
    if ledger not in WITHDRAWAL_LEDGERS:
        raise EntryFault(f"ledger {ledger!r} is not one of: {', '.join(WITHDRAWAL_LEDGERS)}")
    if not (isinstance(message, str) and message):
        raise EntryFault("a withdrawal needs a message id")
    if not writer_ok(by):
        raise EntryFault("a writer is the person or an agent and session")
    entry = {"kind": "withdrawal", "ledger": ledger, "message_id": message, "at": now, "by": by}
    check_row(entry, f"withdrawal of {message!r}", WITHDRAWAL_ROW, EntryFault)
    held = ledgers.words if ledger == "words" else ledgers.questions

    def refused(committed: list[dict]) -> None:
        if not any(
            isinstance(row, dict) and row.get("message_id") == message for row in entries(held)
        ):
            raise EntryFault(f"the {ledger} ledger holds no message {message!r}")
        if any(
            row.get("ledger") == ledger and row.get("message_id") == message for row in committed
        ):
            raise EntryFault(f"{ledger} message {message!r} is already withdrawn")

    refused([row for row in entries(ledgers.withdrawals)])
    append(ledgers.withdrawals, prepare=lambda committed: (refused(committed), [entry])[1])
    return entry
