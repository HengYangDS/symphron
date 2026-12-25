## 1. A failed first append writes nothing

- [ ] 1.1 In `tests/test_item_transaction.py`, hold that an import whose items append fails
      leaves the body as it was, writes no items ledger and no declared hash; done when the new
      test fails on the current code.
- [ ] 1.2 In `src/symphron/record/item_commands.py`, roll the body forward in `_apply` only when
      the items append committed; done when 1.1 passes and the item and record tests pass.

## 2. Text of a words or question row

- [ ] 2.1 In `tests/test_state.py`, hold that a words row and a question row whose text is only
      spaces compute and store as before, while a reading whose text is only spaces is refused;
      done when the new tests fail on the current code.
- [ ] 2.2 In `src/symphron/record/rows.py` and `src/symphron/record/state.py`, require a
      non-blank text only for a reading; done when 2.1 passes and the state and record tests pass.

## 3. One `_events` in the installer

- [ ] 3.1 Delete the unused `_events(document)` from `src/symphron/install/inspect.py`; done when
      `inspect._events` is the declaration reader and the install tests pass.

## 4. Verification

- [ ] 4.1 Run the whole suite, `mise run check`, `openspec validate --all --strict` and the
      readiness proof; done when each reports pass.
