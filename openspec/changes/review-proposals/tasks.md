## 1. One judge call for the hook and a review

- [x] 1.1 Move the hook's judging of one message into `judge_message` in `delivery/judge.py`, used by `propose`; done when the existing judge tests pass unchanged.

## 2. Judging again and the review command

- [x] 2.1 Write failing tests that `symphron proposals review` judges again an abstention whose reason is on `[judge] retry_reasons` (and not one whose reason is not), stores it as a `rejudge` entry, shows the cards one at a time, and stores `accepted`, changed-level, changed-reading and `rejected` verdicts with their seconds, stores nothing for `s` and `q`, and does not show a reviewed message again; done when they fail on the current code for the stated reason.
- [x] 2.2 Add `retry_reasons` and `review_timeout_seconds` to `[judge]` in `conventions.toml` and implement the review in `delivery/review.py` with its CLI entry; done when 2.1 passes.

## 3. Measures and accepted cards

- [ ] 3.1 Write failing tests for `symphron proposals --stats` and `--accepted`, and for the projection's line naming accepted cards not yet quoted by the body; done when they fail on the current code for the stated reason.
- [ ] 3.2 Implement them; done when 3.1 passes and the full suite passes.

## 4. Documentation and close

- [x] 4.1 Document the review, `--stats` and `--accepted` in `docs/en/guide.md`, `docs/zh/guide.md` and `CHANGELOG.md` under `[Unreleased]`; done when all three name them.
- [ ] 4.2 Answer the independent review of the whole change; done when every finding is answered in code or in `design.md`.
- [ ] 4.3 Pass the full proof of the change head; done when `ethos prove --full` reports `proven`.
