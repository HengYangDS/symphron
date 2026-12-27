## Why

A second independent review of the three follow-up fixes found three real defects in
`fix-entry-batch-duplicates`: its new argument checks in `append` run after the ledger is
opened, locked and any uncommitted tail moved aside, so a refused call leaves files or moved
bytes; `aliases` without `kind` or `key` is validated and then silently ignored; and
`unittest.main()` sits in the middle of `tests/test_record_entry_identity.py`, so running the
file directly skips the new tests. The other two fixes had no defects, only test-side nits and
a typed `indexed` input that is iterated twice.

## What Changes

- `append` checks `kind` with `key`/`same`, `aliases` without a kind or key, and the batch
  `aliases` length before it creates, opens or locks the ledger; the test asserts the folder is
  untouched. Tests cover `same` with `kind`, aliases without a kind, an alias match within one
  batch, a `store_words` repeat in one batch, and the test runner guard moves to the end.
- The destination lock test opens its probe with mode 0600; the snapshot test proves the ledger
  is not read when `words` is given.
- `awaiting` delegates to `undestined` in one call; `_own_words` builds a `Live` only when no
  indexed rows are given; `indexed` is typed as a sequence; a test covers an absent mark with a
  withdrawal.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. No behaviour changes beyond refusing misused arguments before touching the ledger.

## Impact

`src/symphron/record/record.py`, `record/destinations.py`, `delivery/destination_section.py`
and the record, destination and withdrawal tests.
