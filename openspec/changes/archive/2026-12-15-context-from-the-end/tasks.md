## 1. Context read from the end

- [x] 1.1 Write failing tests that the previous agent turn is found reading at most two blocks of a long record, and that a turn longer than a block, records in between, a control question, an absent message, a message before any turn, the limit and a last line without a newline give what the read from the start gave; done when, on the current code with `BLOCK` defined, only the two-block test fails.
- [x] 1.2 Read the session record from its end in `extraction/context.py`; done when 1.1 passes and the full suite passes.
- [x] 1.3 Compare the new read with the old on the newest 20 real Claude Code messages of the local records, outside the repository; done when every result is equal.

## 2. Documentation and close

- [x] 2.1 State the read from the end in `CHANGELOG.md` under `[Unreleased]`; done when the judge entry names it.
- [x] 2.2 Answer the independent review of the whole change; done when every finding is answered in code or in `design.md`.
- [x] 2.3 Pass the full proof of the change head; done when `ethos prove --full` reports `proven`.
