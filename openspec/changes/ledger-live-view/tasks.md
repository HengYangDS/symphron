## 1. One live view

- [x] 1.1 In `record/withdrawals.py`, add `Live`; make the five readers ask it for rows;
      make `withdraw_entry` check a duplicate only inside `prepare`.

## 2. Tests

- [x] 2.1 Add tests that a Live reads withdrawals once for both ledgers, keeps original ledger
      indexes, and that the readers still ignore withdrawn rows.

## 3. Verification

- [x] 3.1 Run the repository check; done when `mise run check` reports no failure.
- [ ] 3.2 Run the readiness proof on the committed head; done when it reports pass.
