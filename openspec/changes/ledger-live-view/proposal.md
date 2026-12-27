## Why

The rule that a withdrawn message is ignored by every reader is copied into five readers
(`state.compute`, `view.read_record`, `view.verify_quotes`, `destinations._own_words`,
`destinations.set_destination`), each re-reading and re-validating `withdrawals.jsonl`. A new
withdrawable ledger or a changed withdrawal key has to be found and edited in every reader, and
a reader that forgets the filter silently keeps showing withdrawn words. `withdraw_entry` checks
its refusals once outside the lock and again inside `prepare`, reading the held ledger again.

## What Changes

- `withdrawals.Live` reads the withdrawals ledger once and returns the rows of the words and
  questions ledgers with withdrawn messages left out, with their original ledger indexes.
  `Ledgers.live()` returns one Live for a read.
- The five readers ask the Live for their rows instead of filtering raw entries against their
  own `gone` set; `read_record` passes its Live to `agreement` and `verify_quotes` so one
  projection reads withdrawals once.
- `withdraw_entry` checks the held message once and checks a duplicate inside the `prepare`
  callback against the committed withdrawals list only.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Ownership moves; the accepted specification already describes the behaviour.

## Impact

`src/symphron/record/withdrawals.py`, `ledgers.py`, `state.py`, `view.py`, `destinations.py` and
the withdrawal tests.
