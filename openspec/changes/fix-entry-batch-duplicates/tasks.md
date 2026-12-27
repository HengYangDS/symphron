## 1. Batch duplicates

- [x] 1.1 In `record/record.py`, add `_Committed.add` and call it in `append`; validate `kind`
      with `key`/`same` and the `aliases` length; make `_words_same` refuse a non-words stored
      row.

## 2. Tests

- [x] 2.1 Add tests for equal and differing repeats within one batch, questions repeats, the
      `append` argument refusals and a stored non-words row in the words prefix.

## 3. Verification

- [x] 3.1 Run the repository check; done when `mise run check` reports no failure.
- [ ] 3.2 Run the readiness proof on the committed head; done when it reports pass.
