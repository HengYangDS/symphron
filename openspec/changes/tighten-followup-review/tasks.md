## 1. Append checks and tidy

- [x] 1.1 Move the `append` argument checks before any ledger side effect; refuse `aliases`
      without `kind`/`key`; tidy `awaiting`, `_own_words` and the `indexed` type.

## 2. Tests

- [x] 2.1 Move the test guard to the end; assert the folder is untouched on refusal; add tests
      for `same` with `kind`, aliases without a kind, a batch alias match, a `store_words`
      repeat, the 0600 probe, the snapshot without reads and an absent mark with a withdrawal.

## 3. Verification

- [x] 3.1 Run the repository check; done when `mise run check` reports no failure.
- [ ] 3.2 Run the readiness proof on the committed head; done when it reports pass.
