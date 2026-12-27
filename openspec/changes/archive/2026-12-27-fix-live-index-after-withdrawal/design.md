## Context

`read_record` computes `rows = live.rows("words", words)` and `delivery/context.py` passes
`words=read.rows` to `destination_section.section`, which passes them to `awaiting`. `Live.rows`
returns filtered dicts; `Live.indexed` enumerates any rows given from zero, so the original
ledger position is lost once a withdrawal removes an earlier row. `awaiting` compares the index
with the mark count, which was written as the full words ledger length.

## Goals / Non-Goals

**Goals:** destination comparisons always use the word's ledger index; an unknown ledger name
is refused; tests do not run twice.

**Non-Goals:** no change to the withdrawal filter, the mark file, the destination entry shape,
or the rows of `RecordRead.rows`.

## Decisions

- **Indexed rows:** `RecordRead` gains `indexed: list[tuple[int, dict]]`, built from
  `live.indexed("words", words)`; `rows` is its dicts. `context.py` passes `indexed=read.indexed`
  to `section`, which passes it to `awaiting(ledgers, indexed=...)`. `awaiting` filters them
  through `undestined(ledgers, indexed=...)` and `_own_words`, which skip the re-indexing.
- **Ledger name:** `Live.indexed` raises `ValueError` for a name not in `WITHDRAWAL_LEDGERS` and
  reads `getattr(self.ledgers, ledger)`.
- **Tests:** a `LedgerCase` base holds the setup and `withdraw` helper; `WithdrawLedger` and
  `LiveView` extend it.

## Risks / Trade-offs

- None known: rows and their order are unchanged; only the positions kept beside them are new.
