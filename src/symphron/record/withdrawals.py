"""Withdrawals: an append-only record that a stored words or question message is ignored by
every reader, while its rows stay in their ledger."""

from __future__ import annotations

from collections.abc import Iterable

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


class Live:
    """One reading of the withdrawals ledger: the rows of the words and questions ledgers with
    every withdrawn message left out. The withdrawal set is read once and used by every ledger
    this Live filters."""

    def __init__(self, ledgers):
        self.ledgers = ledgers
        self._gone: set[tuple[str, str]] | None = None

    def gone(self) -> set[tuple[str, str]]:
        if self._gone is None:
            self._gone = withdrawn(self.ledgers)
        return self._gone

    def indexed(self, ledger: str, rows: Iterable[dict] | None = None) -> list[tuple[int, dict]]:
        """The live rows of `ledger` (or of `rows` already read from it) with their ledger
        index."""
        if ledger not in WITHDRAWAL_LEDGERS:
            raise ValueError(f"ledger {ledger!r} is not one of: {', '.join(WITHDRAWAL_LEDGERS)}")
        gone = self.gone()
        if rows is None:
            rows = entries(getattr(self.ledgers, ledger))
        return [
            (index, row)
            for index, row in enumerate(rows)
            if not (
                isinstance(row, dict)
                and isinstance(row.get("message_id"), str)
                and (ledger, row["message_id"]) in gone
            )
        ]

    def rows(self, ledger: str, rows: Iterable[dict] | None = None) -> list[dict]:
        """The live rows of `ledger`, or of `rows` already read from it."""
        return [row for _, row in self.indexed(ledger, rows)]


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
    if not any(isinstance(row, dict) and row.get("message_id") == message for row in entries(held)):
        raise EntryFault(f"the {ledger} ledger holds no message {message!r}")

    def prepare(committed: list[dict]) -> list[dict]:
        if any(
            row.get("ledger") == ledger and row.get("message_id") == message for row in committed
        ):
            raise EntryFault(f"{ledger} message {message!r} is already withdrawn")
        return [entry]

    append(ledgers.withdrawals, prepare=prepare)
    return entry
