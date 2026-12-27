## 1. Indexed rows and ledger names

- [x] 1.1 Add `RecordRead.indexed` and pass it through `context.py` and `section` to `awaiting`;
      validate the ledger name in `Live.indexed`.

## 2. Tests

- [x] 2.1 Split `LiveView` from a shared `LedgerCase`; add tests for the withdrawn index path,
      the unknown ledger refusal, and one withdrawals read across agreement and quotes.

## 3. Verification

- [x] 3.1 Run the repository check; done when `mise run check` reports no failure.
- [x] 3.2 Run the readiness proof on the committed head; done when it reports pass.
