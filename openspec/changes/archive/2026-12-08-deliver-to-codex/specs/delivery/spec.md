## ADDED Requirements

### Requirement: The Codex hook serves only the sessions it is configured for

The Codex hook SHALL act only for a session listed under a record in the person's configuration,
and only until that record's end date.

#### Scenario: A session not listed

- **WHEN** the hook runs for a session id no record lists
- **THEN** it prints nothing and exits successfully

#### Scenario: A record past its end date

- **WHEN** the only record listing the session ended before today
- **THEN** it prints nothing and writes no delivery log

### Requirement: The Codex hook projects the record when the client turns to the model

The Codex hook SHALL put the record's projection in front of the model on a `SessionStart` that
resumes or follows a compaction, and on every prompt, within the character budget the projection
fixes, and SHALL log each delivery with its size and what was shortened or cut.

#### Scenario: A resumed or compacted session starts

- **WHEN** `SessionStart` runs with `source` `resume` or `compact` for a served session
- **THEN** the hook prints one JSON object whose `hookSpecificOutput.additionalContext` is the
  projection, and the record's delivery log gains one entry

#### Scenario: A prompt is submitted

- **WHEN** `UserPromptSubmit` runs for a served session
- **THEN** the hook prints one JSON object whose `hookSpecificOutput.additionalContext` is the
  projection, and the record's delivery log gains one entry

#### Scenario: Another source starts the session

- **WHEN** `SessionStart` runs with a `source` that is neither `resume` nor `compact`
- **THEN** the hook prints nothing

#### Scenario: The projection fails

- **WHEN** the projection raises
- **THEN** the hook prints a context naming the failure and the body's path, exits successfully, and
  no delivery is logged

### Requirement: The Codex hook updates the ledgers at the end of each turn

At the end of each turn the Codex hook SHALL extract the session's words from its transcript, store
what is new, and keep the time and outcome of the update beside the ledgers, stopping at the
configured time limit and continuing at the next turn's end.

#### Scenario: A turn ends

- **WHEN** `Stop` runs for a served session and the payload names its transcript
- **THEN** the words not stored yet are stored and the update's time and outcome are written beside
  the ledgers, and the hook prints nothing

#### Scenario: An update reaches its time limit

- **WHEN** storing has not finished at the configured time limit
- **THEN** the update stops there, records that it was stopped, and the next turn's end continues
  from what was stored

#### Scenario: The payload cannot be read

- **WHEN** standard input is not a JSON object or names no event
- **THEN** the hook prints nothing and exits successfully
