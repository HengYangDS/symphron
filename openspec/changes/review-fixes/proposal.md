## Why

The independent review of `559a790..b464c77` on 2026-12-25 reported three defects.

- `_apply` rolled forward after any exception raised by the two appends, including a failure of
  the items append before it committed. For `record import` on a record with no items ledger, the
  roll-forward rendered the header-only body, replaced the original body and wrote its declared
  hash; a retry of the import then refused because `body.before-items.md` existed. The accepted
  `record` requirement already says that a failure before the first append writes nothing.
- The shared row checker required the text of a words or question row to hold a non-space
  character, where the previous check accepted any non-empty string. A Hermes question-control
  answer of only spaces now fails `store_words` on every turn, and a ledger holding such a row
  from before fails `state.compute` and every projection of its record.
- `install/inspect.py` defined `_events` twice: the new declaration reader and a pre-existing,
  unused document helper that shadows it after import.

## What Changes

- `_apply` rolls the body forward only when the items append committed; a failure of that append
  leaves the body and the declared hash as they were.
- The row checker requires a non-blank text only for a reading; a words or question row needs a
  non-empty string, as before. A reading's text stays non-blank.
- The unused `_events(document)` helper is deleted from `install/inspect.py`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Each fix restores behaviour the accepted specifications already state; no requirement text
changes, so `.openspec.yaml` sets `skip_specs: true`.

## Impact

`src/symphron/record/item_commands.py`, `src/symphron/record/rows.py`,
`src/symphron/record/state.py`, `src/symphron/install/inspect.py` and their tests. No command,
output text, file name or ledger format changes.
