## 1. Codex message identity

- [x] 1.1 In `tests/test_extract_codex_completed.py` and `tests/test_extract_codex_place.py`,
      expect a paired Codex message to carry the message record's id and time, its completed item
      confirming only the text; done when the tests fail on the current extractor.
- [x] 1.2 In `src/symphron/extraction/extract_codex.py`, return every message with its own
      record's id and time and carry the completed item's id as an alias; done when 1.1 passes.
- [x] 1.3 In `src/symphron/record/record.py`, match stored words ignoring `evidence` and through
      the alias when the stored entry's id is the completed item's; done when the new tests in
      `tests/test_record.py` pass.
- [x] 1.4 In `tests/test_record.py`, hold that a message stored under a completed item's id is
      present when it comes back under the message record's id, and that a different evidence
      alone adds nothing; done when both fail before 1.3 and pass after.

## 2. Ledgers value

- [x] 2.1 Add `src/symphron/record/ledgers.py` with `Ledgers`: typed members for every file in
      the folder and `agreement()`, `verify_quotes()`, `status(session)`, `cursor(file)`,
      `place(agent, file, session)`; done when `tests/test_ledgers_value.py` passes on a value
      built from an invented folder.
- [x] 2.2 Make `record["ledgers"]` a `Ledgers` in `config.py`; move `view.read_record`,
      `view.project`, `view.verify_quotes`, `state.compute`, `items.load`, `items.latest_texts`,
      `items.require_ledger`, `destinations.*` and the item commands onto it; delete the
      `*_path` helpers and `context._ledgers`; done when the suite passes.
- [x] 2.3 Update the test helpers and call sites to build one `Ledgers`; done when the suite
      passes with no literal ledger file name in a caller.

## 3. Delivery serving and update sources

- [x] 3.1 Add `delivery/sources.py` with `Served`, `served()` and `SessionSource` classes for
      Claude Code, Codex and Hermes whose `update(record, session, deadline)` returns the status
      fields; done when the hook tests pass through them.
- [x] 3.2 Replace `_served`, the per-agent work closures and `_update` in `delivery/hook.py`
      with `served()` and `update_session()`; keep the three payload adapters' output strings and
      events; done when the hook test files pass unchanged in behaviour.
- [x] 3.3 Give records `in_force(day)` in `record/config.py`; use it in serving, the hook,
      `registry`, `check` and `destinations`; done when no caller compares `until` itself.

## 4. Install inspection

- [x] 4.1 Add `install/inspect.py` with `Inspect.agent(name)` and `Inspect.runs()`; plan, check
      and apply read it; `check.py` imports no private name from `install.py`; done when the
      install test files pass.

## 5. Questions and extraction primitives

- [x] 5.1 Move `store_questions` into `record/record.py` beside `store_words`; `extraction` no
      longer imports `record`; done when `tests/test_questions.py` and the hook tests pass.
- [x] 5.2 Move the shared primitives into `extraction/primitives.py` under public names; the
      three readers and the question walker import from it; done when no cross-module import of
      an underscore name remains.

## 6. Items from the ledger

- [x] 6.1 Add `items_of(loaded, readings)` building `Item` values directly; `read_record` and
      `registry._report` use it instead of `parse_body(render(...))`; done when the view,
      projection and record status tests pass with the same output.

## 7. Verification

- [x] 7.1 Run the whole suite, formatting, lint, `openspec validate --all --strict` and the
      readiness proof; done when each reports pass.
- [ ] 7.2 One independent read-only review of the Change; done when each finding is answered in
      code or in the design.
