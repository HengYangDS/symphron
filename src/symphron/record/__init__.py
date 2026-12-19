"""The record: its append-only ledgers, the agreement state computed from them, the projection."""

from .config import ConfigFault, JudgeFault, records
from .destinations import DestinationFault, listing, set_destination
from .record import (
    LedgerBusy,
    LedgerFault,
    RewrittenWords,
    Unfinished,
    append,
    committed_entries,
    entries,
    store_words,
    verify,
    word_key,
    word_matches,
)
from .redact import RedactionUnavailable, redact_texts, redacted_matches
from .registry import RecordFault, declare, extend, states
from .state import (
    Reading,
    State,
    StateFault,
    answer_text,
    collapse,
    compute,
    reading_entry,
    reading_key,
    store_readings,
)
from .view import BodyFault, Item, Projection, parse_body, project, sync_readings, verify_quotes

__all__ = [
    "BodyFault",
    "ConfigFault",
    "DestinationFault",
    "Item",
    "JudgeFault",
    "LedgerBusy",
    "LedgerFault",
    "Projection",
    "Reading",
    "RecordFault",
    "RedactionUnavailable",
    "RewrittenWords",
    "State",
    "StateFault",
    "Unfinished",
    "answer_text",
    "append",
    "collapse",
    "committed_entries",
    "compute",
    "declare",
    "entries",
    "extend",
    "listing",
    "parse_body",
    "project",
    "reading_entry",
    "reading_key",
    "records",
    "redact_texts",
    "redacted_matches",
    "store_readings",
    "set_destination",
    "states",
    "store_words",
    "sync_readings",
    "verify",
    "verify_quotes",
    "word_key",
    "word_matches",
]
