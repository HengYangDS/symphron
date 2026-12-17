## MODIFIED Requirements

### Requirement: The Hermes hook updates the ledgers at the end of each turn

At the end of each turn the Hermes hook SHALL extract the session's words from its store, reading
the rows stored since the previous update, store what is new, and keep the time and outcome of the
update, and the place it read to, beside the ledgers, stopping at the configured time limit and
continuing at the next turn's end. A control reply keeps its question with the word; the hook
writes no question log for the session.

#### Scenario: A turn ends

- **WHEN** `post_llm_call` runs for a served session
- **THEN** the words not stored yet are stored and the update's time and outcome are written beside
  the ledgers, and the hook prints nothing

#### Scenario: A second turn ends

- **WHEN** a turn ends after an update that read the store to its last row
- **THEN** only the rows stored since are read, and a message the earlier update returned is not returned again

#### Scenario: A row changed in place

- **WHEN** a row the earlier update read changed in place
- **THEN** it is not read again: the client changes only the flags that say which stored copy of a message stands, and a message's text does not change

#### Scenario: An update reaches its time limit

- **WHEN** storing has not finished at the configured time limit
- **THEN** the update stops there, records that it was stopped, and the next turn's end continues from what was stored

#### Scenario: The payload cannot be read

- **WHEN** standard input is not a JSON object or names no event
- **THEN** the hook prints nothing and exits successfully

### Requirement: The Claude Code hook never blocks a turn and never hides a failure

The Claude Code hook SHALL exit without blocking the agent on any failure, and SHALL put a failure
of the projection in front of the agent in place of the projection.

#### Scenario: The projection fails

- **WHEN** the projection cannot be made, for example because the body is missing
- **THEN** the hook returns a short context naming the failure and the body's path, and exits
  successfully

#### Scenario: The hook itself fails

- **WHEN** the hook fails before it can project, for example because its package cannot be imported
- **THEN** on a prompt or a session start it returns a short context naming the failure, at the
  end of a turn it prints nothing, and it exits successfully

#### Scenario: The payload cannot be read

- **WHEN** the hook's input is not a payload it can read, is nested too deeply to parse, or names
  a session or start source that is not plain text
- **THEN** it prints nothing and exits successfully

#### Scenario: The command cannot run

- **WHEN** the `symphron` command is missing or fails before it can answer, on a prompt, a
  session start or the end of a turn
- **THEN** the client's own report of the failed hook is the only signal: symphron writes no
  projection and no delivery line, and the turn is not blocked

### Requirement: An abstention is stored in place of a failed answer

The judge wait SHALL not exceed the update's remaining time. When the sidecar is still running at
its time limit, the sidecar and every process it started in its process group SHALL be stopped.
Every failure SHALL be
stored as an abstention naming its reason without blocking the turn. An agreement answer SHALL be
stored only when the record's agree list matches the whole message and a restatement is stored.

#### Scenario: A turn ends with a judge configured

- **WHEN** `Stop` runs for a served session whose configuration names a judge sidecar, and the
  words ledger holds a message the person typed for that session with no proposal entry yet
- **THEN** the hook runs the sidecar once for the latest such message, appends one proposal
  entry to the proposals ledger beside the record's ledgers, leaves the words, question and
  reading ledgers and the body as they were, and prints nothing

#### Scenario: No judge is configured

- **WHEN** `Stop` runs and the configuration names no judge sidecar
- **THEN** the hook writes no proposals ledger and no proposal entry

#### Scenario: Only messages that are not the person's

- **WHEN** `Stop` runs and the words ledger holds no own or control message for the session, only
  relayed or pending messages
- **THEN** the sidecar is not run and no proposal entry is written

#### Scenario: The sidecar cannot be run

- **WHEN** the configured command is missing or cannot be started, exits with an error, or writes
  output that is not a JSON object
- **THEN** an abstention entry naming the reason is appended, the hook exits successfully, and
  the update's status stays successful

#### Scenario: The sidecar's answer names a kind that is not text

- **WHEN** the sidecar's JSON answer has a `kind` that is not a string, such as a list or an object
- **THEN** an abstention entry naming that kind is appended, the hook exits successfully, and the
  update's status stays successful

#### Scenario: The sidecar reaches its time limit

- **WHEN** the sidecar has not answered by the smaller of its configured time and the update's
  remaining time
- **THEN** the sidecar and the processes it started in its process group are stopped, an
  abstention entry naming the deadline is appended, and the hook exits successfully

#### Scenario: The judge configuration cannot be used

- **WHEN** the `[judge]` table is malformed
- **THEN** the ledgers are still updated and an abstention entry naming the fault is appended

#### Scenario: A second Stop for the same message

- **WHEN** `Stop` runs again for a turn whose message already has a proposal entry
- **THEN** the sidecar is not run and no second entry is stored for that message

#### Scenario: An agreement answer

- **WHEN** the sidecar answers `confirm`, `reject` or `no_change` for a message whose whole text
  does not match the record's agree list, or when no restatement is recorded for the session
- **THEN** the stored answer is `ambiguous` with a reason that the agreement is not on the
  record's evidence
