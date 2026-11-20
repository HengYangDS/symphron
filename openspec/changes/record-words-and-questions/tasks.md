## 1. Ledger and words

- [x] 1.1 Write failing tests for every ledger and words scenario of the spec delta, on temporary folders; done when each fails because the module is missing.
- [x] 1.2 Add `record.py` with the ledger and the words store; done when those tests pass.

## 2. Question log

- [x] 2.1 Write failing tests for every question-log scenario, on invented Claude Code records; done when each fails because the module is missing.
- [x] 2.2 Add `conventions.toml`, the two criteria fields and `questions.py`; done when the whole suite passes.
- [x] 2.3 Run the question log read-only on one real Claude Code log outside the repository and compare its count of questions with an independent tally of the control calls; done when the two agree and the note outside the repository records both. (Run 2026-11-20 18:38 on one log: 15 form questions and 62 button questions logged, the same as a tally read from the raw records; 11 restatements without a marker, since agents do not write markers yet; 376 words stored, a second store added none, both ledgers verify.)

## 3. Close

- [ ] 3.1 `openspec validate --all --strict` passes and the change is archived into `openspec/specs/`.
