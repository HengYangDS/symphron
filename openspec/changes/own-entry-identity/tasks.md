## 1. One entry kind and one settlement

- [x] 1.1 In `record/record.py`, add `EntryKind`, `words_kind`, `questions_kind`, the committed
      index and `_settle`; make `_store` and `append` use them.

## 2. Tests

- [x] 2.1 Add tests for append with `kind` (equal, rewrite, legacy index, alias) and move
      `store_words` and `store_questions` to the kinds.

## 3. Verification

- [x] 3.1 Run the repository check; done when `mise run check` reports no failure.
- [ ] 3.2 Run the readiness proof on the committed head; done when it reports pass.
