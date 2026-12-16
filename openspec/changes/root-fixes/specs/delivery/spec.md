## MODIFIED Requirements

### Requirement: A proposal that cannot be stored is recorded in the session status

When a judge's answer cannot be appended to the proposals ledger, the hook SHALL record the
failure in the served session's status without blocking the turn, and the next projection of
that session SHALL state that the proposal was not stored and why, from the same status write
that records the update's outcome. A message whose proposal entry is already stored SHALL keep
that entry and record no failure.

#### Scenario: The proposal cannot be stored

- **WHEN** the proposal entry cannot be appended to the proposals ledger, for example because
  another writer holds its lock past the wait or the folder cannot be written
- **THEN** the words stored in that update stay stored, the session's status records the failure,
  the next projection of that session states that the proposal was not stored and why, and the
  hook exits successfully

#### Scenario: The failure joins the update's outcome

- **WHEN** a turn ends with a judge configured and the proposal cannot be stored, or the judge
  fails in a way its own handling does not catch
- **THEN** the session's status is written twice in that turn's end, once as the update starts and
  once with the update's outcome and the failure together, and the outcome stays successful

#### Scenario: A message whose proposal is already stored

- **WHEN** `Stop` runs again for a message that already has a proposal entry and the new entry
  differs from the stored one
- **THEN** the stored entry stays, no second entry is written, and the status records no failure
