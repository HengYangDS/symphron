## MODIFIED Requirements

### Requirement: The Claude Code hook projects the record at the moments the agent offers

The Claude Code hook SHALL put the record's projection in front of the model on the first prompt of a
session that has received none, and when a session is resumed, cleared, compacted or forked, and SHALL
log each delivery.

#### Scenario: A prompt

- **WHEN** the person submits the first prompt of a served session
- **THEN** the hook returns the projection as context for that prompt and logs the delivery with its size and what was shortened or cut

#### Scenario: A resumed or compacted session

- **WHEN** a served session starts again after a resume, a clear, a compaction or a fork
- **THEN** the hook returns the projection with a line saying that earlier projections in the conversation are replaced

#### Scenario: A projection that cut items

- **WHEN** the projection shortened or cut items or exceeded its budget
- **THEN** the hook also returns a short message for the person naming the counts

### Requirement: The Codex hook projects the record when the client turns to the model

The Codex hook SHALL put the record's projection in front of the model on a `SessionStart` that
resumes or follows a compaction, and on the first prompt of a session that has received none, within
the character budget the projection fixes, and SHALL log each delivery with its size and what was
shortened or cut.

#### Scenario: A resumed or compacted session starts

- **WHEN** `SessionStart` runs with `source` `resume` or `compact` for a served session
- **THEN** the hook prints one JSON object whose `hookSpecificOutput.additionalContext` is the
  projection, and the record's delivery log gains one entry

#### Scenario: A prompt is submitted

- **WHEN** `UserPromptSubmit` runs for the first time in a served session
- **THEN** the hook prints one JSON object whose `hookSpecificOutput.additionalContext` is the
  projection, and the record's delivery log gains one entry

#### Scenario: Another source starts the session

- **WHEN** `SessionStart` runs with a `source` that is neither `resume` nor `compact`
- **THEN** the hook prints nothing

#### Scenario: The projection fails

- **WHEN** the projection raises
- **THEN** the hook prints a context naming the failure and the body's path, exits successfully, and
  no delivery is logged

## ADDED Requirements

### Requirement: A later prompt brings only what is new

On a prompt of a Claude Code or Codex session whose delivery is logged, the hook SHALL add only a
ledger update that failed or did not finish, the session's own messages without a destination, the
selected items changed since that delivery, and the items that left force since. With none of these it
SHALL add and log nothing. When they do not fit the budget it SHALL deliver the projection.

#### Scenario: Nothing new

- **WHEN** a prompt follows a logged delivery and nothing changed, failed or waits for a destination
- **THEN** the hook prints nothing and the delivery log gains no entry

#### Scenario: An item changed

- **WHEN** an item in force that applies to the session was written after the session's last delivery
- **THEN** the next prompt brings that item's lines and not those of unchanged items, and the prompt
  after it does not repeat them

#### Scenario: An item left force

- **WHEN** an item that was in force at the last delivery is done, replaced, or withdrawn since
- **THEN** the next prompt names the item and its state

#### Scenario: A failed update

- **WHEN** the session's last ledger update failed
- **THEN** each prompt says so until an update succeeds

#### Scenario: A message of another session

- **WHEN** only messages typed in other sessions have no destination
- **THEN** a later prompt does not list them

#### Scenario: More changes than fit

- **WHEN** the changed items exceed the budget
- **THEN** the prompt brings the projection, with its counts

#### Scenario: The delivery log cannot be read

- **WHEN** the log cannot be read or names no delivery to the session
- **THEN** the prompt brings the projection
