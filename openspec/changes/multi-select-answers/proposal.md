## Why

Claude Code records the answer to a multi-select question as a list of the chosen labels. The
extraction accepts only text there and stops, so one such answer keeps every message of its
conversation out of the ledgers from that point on.

## What Changes

- A form answer that is a list of texts is returned as one control reply: the texts in the order the
  record states them, without the blank ones, joined by `"; "`, the separator of a Hermes
  multi-select answer.
- A list that holds anything but text still stops the run.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `extraction`: which form answers are read, and which stop the run.

## Impact

`src/symphron/extraction/extract.py`, `tests/test_form_answer_types.py` and `CHANGELOG.md`. A
conversation that stopped at such an answer is read on from there at its next update.
