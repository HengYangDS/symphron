## 1. One hook-event declaration

- [x] 1.1 Add `src/symphron/delivery/events.py` with the per-agent events, start sources and
      projected starts; make the hook, classifier, installer `ENTRIES` and the CLI error path read
      it; done when `tests/test_hook_event_declaration.py` passes and the hook and install suites
      pass unchanged in behaviour.

## 2. Items built from the ledger

- [x] 2.1 In `tests/test_item_show_label.py`, hold that `item show` read an item from the ledger
      without rendering and parsing it back, and that a field label is refused by the body
      grammar's label rule; done when the tests fail on the current code.
- [x] 2.2 Make `item show` take its item from `items_of` and the label check use a `view`
      function built on the body grammar's label rule; done when 2.1 passes and the item tests
      pass.

## 3. One item transaction; import uses it

- [x] 3.1 In `tests/test_item_transaction.py`, hold that `record import` puts the body back in
      step with the ledger when a failure follows its first append; done when the test fails on
      the current code.
- [x] 3.2 In `src/symphron/record/item_commands.py`, give the item commands one editing transaction
      that owns the lock, body guard and writer check, and make `record import` stage, append and
      recover through `_apply`; done when 3.1 passes and the item and record tests pass.

## 4. One ledger store

- [x] 4.1 In `tests/test_record.py`, hold that a question stored with a redaction is matched
      through its marks and an unredacted one whole, as a word is; done when the test fails on
      the current question store.
- [x] 4.2 In `src/symphron/record/record.py`, make `store_words` and `store_questions` share one
      store function for the once-only, redaction, deadline and append policy; done when 4.1 and
      the words and question tests pass.

## 5. Direct internal imports

- [ ] 5.1 Make the modules of `record` import each other directly at module level and keep the
      package surface to what callers outside the package use; done when no function-local import
      breaks a cycle in `record` and the suite passes.

## 6. One row checker

- [ ] 6.1 In `src/symphron/record/state.py`, validate reading, word/question and item rows through
      one row-checker interface on write and on read, with one hashing helper; done when the
      malformed-row tests pass and the checker has one declaration per ledger.

## 7. Verification

- [ ] 7.1 Run the whole suite, `mise run check`, `openspec validate --all --strict` and the
      readiness proof; done when each reports pass.
