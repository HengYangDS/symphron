## 1. Ledger and words

- [x] 1.1 Write failing tests for every ledger and words scenario of the spec delta, on temporary folders; done when each fails because the module is missing.
- [x] 1.2 Add `record.py` with the ledger and the words store; done when those tests pass.

## 2. Question log

- [x] 2.1 Write failing tests for every question-log scenario, on invented Claude Code records; done when each fails because the module is missing.
- [x] 2.2 Add `conventions.toml`, the two criteria fields and `questions.py`; done when the whole suite passes.
- [x] 2.3 Run the question log read-only on one real Claude Code log outside the repository and compare its count of questions with an independent tally of the control calls; done when the two agree and the note outside the repository records both. (Run 2026-11-20 18:38 on one log: 15 form questions and 62 button questions logged, the same as a tally read from the raw records; 11 restatements without a marker, since agents do not write markers yet; 376 words stored, a second store added none, both ledgers verify. Rerun 19:07 after the review fixes: 15 and 62 again, plus 13 questions asked in reply text and 15 restatements, all unmarked; 105 entries and 378 words stored, a second store added none.)

## 3. Review

- [x] 3.1 Have an independent seat on another model look for silent defects, one round decided in advance, and fix each finding test-first; done when the suite passes with a test per finding. (2026-11-20 18:45–19:08: six findings, all real — last line edited or removed unseen, an unencodable batch partly written, one button reply stored twice under two questions, questions in reply text unlogged and refused control calls logged, markers bound to a whole text or to the first of two versions, malformed control input or surrogates escaping as the wrong error. Fixed with a head file, encoding before writing, a key per record for buttons, cutting reply text into pieces, refusal from the criteria, and stops; 152 tests.)

## 4. Close

- [x] 4.1 `openspec validate --all --strict` passes and the change is archived into `openspec/specs/`.
