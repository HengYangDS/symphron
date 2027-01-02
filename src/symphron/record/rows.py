"""What a stored row of a ledger must state, checked the same way whenever the row is written or
read: its required fields and their types, an identifier, a positive version, the text whose hash
the row carries, its time with a zone, the fields optional but textual, and the ledger's own
checks."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime


class StateFault(Exception):
    """A ledger entry the agreement state cannot be computed from."""


WORDS_FIELDS = {
    "kind": str,
    "agent": str,
    "session": str,
    "message_id": str,
    "timestamp": str,
    "source": str,
    "text": str,
    "sha256": str,
}
QUESTION_FIELDS = {
    "kind": str,
    "agent": str,
    "session": str,
    "message_id": str,
    "timestamp": str,
    "position": int,
    "text": str,
    "sha256": str,
}


def text_hash(text: str) -> str:
    """The hash a stored row states for its text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def positive(value: object) -> bool:
    """Whether a value is a positive whole number."""
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def moment(value: object, where: str, fault: type[Exception]) -> datetime:
    """The time a row states, with its zone; a time that is not one stops with the ledger's
    fault."""
    if not isinstance(value, str):
        raise fault(f"{where} has no time")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise fault(f"{where} has a time that is not a time: {value!r}") from None
    if parsed.tzinfo is None:
        raise fault(f"{where} has a time without a zone: {value!r}")
    return parsed


@dataclass(frozen=True)
class Row:
    """What one ledger's stored rows hold, beside the ledger's own checks: the required fields and
    their types, the fields holding its identifier and version, the text whose hash it carries
    in `sha256`, its time field, and the optional fields that must be text when present."""

    kind: str
    required: dict[str, type] = field(default_factory=dict)
    identifier: str | None = None
    version: str | None = None
    text: str | None = None
    time: str = "timestamp"
    optional_text: tuple[str, ...] = ()
    check: Callable[[dict, str, type[Exception]], None] | None = None
    non_blank: bool = (
        False  # the text must hold more than spaces; words and questions need only be non-empty
    )


def check_row(row: object, where: str, rules: Row, fault: type[Exception]) -> datetime:
    """One stored row after the checks its ledger shares, on write as on read; returns its
    time."""
    if not isinstance(row, dict):
        raise fault(f"{where} is not a row")
    for name, expected in rules.required.items():
        value = row.get(name)
        wrong = not isinstance(value, expected) or (expected is int and isinstance(value, bool))
        if wrong or (expected is str and not value):
            raise fault(f"{where} lacks a valid {name}")
    if "entry" in row and not (isinstance(row["entry"], str) and row["entry"]):
        raise fault(f"{where} has an entry that is not an identifier")
    if "version" in row and not positive(row["version"]):
        raise fault(f"{where} has a version that is not a positive number")
    if rules.identifier is not None:
        ident = row.get(rules.identifier)
        if not (isinstance(ident, str) and re.fullmatch(r"\S+", ident)):
            raise fault(f"{where} has an identifier that is not a text: {ident!r}")
    if rules.version is not None and not positive(row.get(rules.version)):
        raise fault(f"{where} has a version that is not a positive number")
    if rules.text is not None:
        text = row.get(rules.text)
        if not (isinstance(text, str) and (text.strip() if rules.non_blank else text)):
            raise fault(f"{where} has no text")
        if row.get("sha256") != text_hash(text):
            raise fault(f"{where} carries a hash that is not the hash of its text")
    for name in rules.optional_text:
        if name in row and not (isinstance(row[name], str) and row[name]):
            raise fault(f"{where} has a {name} that is not a text")
    if rules.check is not None:
        rules.check(row, where, fault)
    return moment(row.get(rules.time), where, fault)


def checked_rows(rows: list[dict], rules: Row, fault: type[Exception]) -> list[dict]:
    """Rows with their checks passed and their times beside them; a malformed row stops with the
    ledger's fault naming it."""
    out = []
    for number, row in enumerate(rows, start=1):
        ident = row.get("message_id") if isinstance(row, dict) else None
        where = f"{rules.kind} entry {number} ({ident!r})"
        out.append(row | {"_at": check_row(row, where, rules, fault)})
    return out


def _question_row(row: dict, where: str, fault: type[Exception]) -> None:
    if row.get("kind") not in ("question", "restatement"):
        raise fault(f"{where} has a kind that is neither question nor restatement")
    for name in ("control", "call_id"):
        if name in row and not (isinstance(row[name], str) and row[name]):
            raise fault(f"{where} has a {name} that is not a non-empty text")


def is_words(row: dict) -> bool:
    """Whether a words-ledger row is one of the person's own words."""
    return row.get("kind") == "words"


def _words_row(row: dict, where: str, fault: type[Exception]) -> None:
    if not is_words(row):
        raise fault(f"{where} has a kind that is not words")


WORDS_ROW = Row("words", required=WORDS_FIELDS, text="text", check=_words_row)
QUESTION_ROW = Row("question-log", required=QUESTION_FIELDS, text="text", check=_question_row)
WITHDRAWAL_LEDGERS = ("words", "questions")
WITHDRAWAL_FIELDS = {
    "kind": str,
    "ledger": str,
    "message_id": str,
    "at": str,
    "by": dict,
}


def writer_ok(by: object) -> bool:
    """Whether a writer is the person or an agent and its session."""
    if by == {"person": True}:
        return True
    return (
        isinstance(by, dict)
        and set(by) == {"agent", "session"}
        and all(isinstance(value, str) and value for value in by.values())
    )


def _withdrawal(row: dict, where: str, fault: type[Exception]) -> None:
    if row["kind"] != "withdrawal":
        raise fault(f"{where} is not a withdrawal")
    if row["ledger"] not in WITHDRAWAL_LEDGERS:
        raise fault(f"{where} names a ledger that is not one of: {', '.join(WITHDRAWAL_LEDGERS)}")
    if not writer_ok(row["by"]):
        raise fault(f"{where} has a writer that is neither the person nor an agent and session")


WITHDRAWAL_ROW = Row("withdrawal", required=WITHDRAWAL_FIELDS, time="at", check=_withdrawal)
