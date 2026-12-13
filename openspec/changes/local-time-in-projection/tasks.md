# Tasks

Each task is test-first: the test is written and seen to fail for the stated reason before the code
changes.

## 1. The time of the turn

- [x] 1.1 Write the failing tests, with the process's zone set to one at +05:45: a Claude Code
      prompt's context says the turn's message arrived at the hook's time in local time with its
      offset; so do a Codex prompt's and a Hermes turn's; a compacted Claude Code session's context
      keeps the replacement line first and then says when the projection was made. Done when they
      fail on the current code because no such line exists.
- [x] 1.2 Add the line in `_context`. Done when 1.1 passes.

## 2. The ledger time

- [x] 2.1 Write the failing tests: after an update, the status line states its time in local time
      with its offset; a status time that is not in the hook's stamp form is shown as stored. Done
      when the first fails on the current code because the stamp is printed in UTC.
- [x] 2.2 Convert the three times in `_status_line`. Done when 2.1 and the existing tests pass.

## 3. Close

- [x] 3.1 Run the repository's gates and an independent review of the whole Change. Done when each
      review finding is answered in code or in the design.
- [x] 3.2 Run the full proof on the head that answers the review. Done when the proof passes.
