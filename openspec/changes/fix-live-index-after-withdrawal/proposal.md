## Why

The independent review of `ledger-live-view` found that a delivery path still loses original
ledger positions: `view.read_record` hands `destinations.awaiting` rows already filtered by
withdrawals, and `Live.indexed` numbers that shorter list from zero, so a word stored after a
withdrawal at a position past the mark is never listed as needing a destination. The review
also found that `Live.indexed` silently reads the questions ledger for an unknown ledger name,
and that `LiveView` inherits every `WithdrawLedger` test and runs them twice.

## What Changes

- `read_record` keeps the words rows with their ledger indexes (`RecordRead.indexed`) and the
  delivery context hands those to the destination section; `awaiting` takes indexed rows and
  compares each word's ledger index with the mark. `section` takes `indexed` instead of `words`.
- `Live.indexed` refuses a ledger outside `WITHDRAWAL_LEDGERS` and reads the ledger named.
- `LiveView` shares a fixture base with `WithdrawLedger` instead of inheriting its tests; tests
  cover one withdrawals read across agreement and quotes, the `live` inputs, and the withdrawn
  index path.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The accepted specification already says a withdrawal does not move the mark comparison.

## Impact

`src/symphron/record/view.py`, `delivery/context.py`, `delivery/destination_section.py`,
`record/destinations.py`, `record/withdrawals.py` and the withdrawal and view tests.
