## 1. A proposal that cannot be stored is named

- [x] 1.1 Write failing tests that a Stop whose proposal cannot be appended (a proposals ledger held locked past the wait) keeps the words stored, writes the failure into the session status, and makes the next projection state that the proposal was not stored and why; and that a message whose entry is already stored records no failure; done when they fail on the current code for the stated reason.
- [x] 1.2 Return the failure from `propose`, write it into the session status in `handle`, and state it in `_status_line`; done when 1.1 passes and the full suite passes.

## 2. One read of the words ledger per event

- [x] 2.1 Write failing tests that one prompt projection reads `words.jsonl` once through the hook, and that `store_words` reuses its committed read while the head still pins it and reads the ledger again when another writer appended in between; done when they fail on the current code for the stated reason.
- [x] 2.2 Let `verify_quotes`, `compute`, `project` and the accepted-card helpers take the parsed words rows, pass them from `hook._context`, and let `append(..., seen=...)` reuse the snapshot `store_words` already read; done when 2.1 passes and the full suite passes.

## 3. The depth check matches whole strings

- [x] 3.1 Add cases for an escaped quote followed by brackets in a string, a backslash at the end of the text, and brackets after an unterminated string, then replace the character loop in `reading._refuse_past_the_limit` with one compiled pattern; done when `tests/test_reading.py` passes.

## 4. The proposals command reuses the words index

- [x] 4.1 Replace the inline words index in `cli._proposals` with `review.words_by_identity`; done when the `symphron proposals` tests pass unchanged.

## 5. Retire the Codex delivery-check plugin

- [x] 5.1 Remove `adapters/codex/`, `.agents/plugins/marketplace.json`, `tests/test_codex_delivery_hook.py` and the `adapters` coverage source; done when no file references the removed path and the full suite passes.

## 6. Documentation and review

- [x] 6.1 Record the change in `CHANGELOG.md` under `[Unreleased]`; done when the Fixed, Changed and Removed entries name the behavior above.
- [x] 6.2 Answer the independent review of the whole change; done when every finding is answered in code or in `design.md`. (2026-12-16: eight findings answered in `design.md`; findings 1, 2 and 4, plus the keyword-only `words` parameters and the test gaps, changed in code.)
