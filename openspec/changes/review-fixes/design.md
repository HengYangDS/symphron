## Context

The independent review of `559a790..b464c77` (2026-12-25) reproduced the first two defects and
named the third by reading.

- `record/item_commands.py` `_apply` catches any exception from the items append and the readings
  append alike and calls `_roll_forward`. `load` on a missing items ledger is empty, so a fresh
  import's first append failing writes the generated header-only body over the person's file and a
  declared hash for it.
- `record/rows.py` `check_row` asks `text.strip()` for every row that carries text. Before the
  shared checker, `state.checked_rows` accepted any non-empty string, and `extract_hermes.py`
  accepts a control answer of only spaces.
- `install/inspect.py` has `_events(agent)` (used by `ENTRIES`) and `_events(document)` (unused
  since the change that replaced it); the later definition shadows the former at import time.

## Goals / Non-Goals

**Goals:** a failed first append writes nothing; a words or question row with a non-empty text is
accepted as before while a reading's text stays non-blank; one `_events` function remains in
`inspect.py`.

**Non-Goals:** no change to commands, output, file names, ledger formats or specifications; no
change to what Hermes stores beyond restoring acceptance.

## Decisions

- **Roll forward only after the items append committed.** The items append gets its own `try`
  that removes the scratch file and re-raises; `_roll_forward` runs only for a failure of the
  readings append that follows a committed items append. With an empty items batch a readings
  failure commits nothing either, so the body stays as it was.
- **A reading's text is non-blank; a words or question row's text is non-empty.** `Row` gains
  `non_blank`, set only by `READING_ROW`. `WORDS_ROW` and `QUESTION_ROW` keep the previous
  `not row[name]` acceptance, so existing ledgers and Hermes answers of spaces are read and stored
  as before.
- **Delete `_events(document)`.** Nothing calls it; `_events(agent)` stays.

## Risks / Trade-offs

- A words or question row whose text is only spaces stays storable, as it was before the shared
  checker. Changing that would be a specification change and is not part of this fix.
- Not rolling forward on a readings failure with an empty items batch rewrites nothing; the body
  was checked to equal the ledger just before the command ran, so it remains in step.
