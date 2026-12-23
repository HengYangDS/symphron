## Why

A reply that equals a button's label is taken for the answer to the question the button asked, and such an
answer can approve an action. Which reply answers which question is told by their order in the session's
record, and two things disturb that order. A client may write a history into the record again: one that
ends at a question opens it again, and the next "Yes", typed about anything, passes for its answer, even
when the person had refused. And a message sent while the agent works stands after a question that the
agent asked meanwhile: a "Yes" typed before the question was seen was taken for its answer. The first was
shown on invented records; the second was found in one of 675 real answers.

## What Changes

- An offer of buttons opens once. When the record holds it again, it is answered only by the message that
  answered it then.
- What was sent before an offer was made neither answers nor closes it.
- An offer that was withdrawn, or refused before it was shown, stays closed.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `extraction`: which message answers an offer.

## Impact

- `extract.py`, its tests and `CHANGELOG.md`. The cursor of a session keeps, for each offer, which message
  closed it. A cursor of an earlier version is read; the offers it does not know are treated as new.
