## Why

A reply that equals a button's label is taken for the answer to the question the button asked, and such an
answer can approve an action. Which reply answers which question is told by their order in the session's
record, and two things disturb that order. A client may write a history into the record again: one that
ends at a question opens it again, and the next "Yes", typed about anything, passes for its answer, even
when the person had refused. And a message sent while the agent works stands after a question that the
agent asked meanwhile: a "Yes" typed before the question was seen was taken for its answer. The first was
shown on invented records; the second was found twice
among 2,020 real answers.

## What Changes

- A question and a user-role record are judged once, however often the client writes them. A question that
  was answered, withdrawn or never shown does not open again.
- A history that one read holds twice no longer stops the read.
- What was sent before a question was asked does not answer it.
- A session that an earlier version read is read once more for what was judged there; nothing of it is
  stored again.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `extraction`: which message answers a question, and what a repeated record gives.
- `record`: what the question log does with a repeated record.

## Impact

- `extract.py`, `questions.py`, `incremental.py`, their tests and `CHANGELOG.md`. A session's cursor keeps a
  mark for each question and each user-role record judged.
