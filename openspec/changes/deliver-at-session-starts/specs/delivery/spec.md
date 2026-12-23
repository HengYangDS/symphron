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
resumes, forks or follows a compaction, and on the first prompt of a session that has received none, within
the character budget the projection fixes, and SHALL log each delivery with its size and what was
shortened or cut.

#### Scenario: A resumed or compacted session starts

- **WHEN** `SessionStart` runs with `source` `resume`, `fork` or `compact` for a served session
- **THEN** the hook prints one JSON object whose `hookSpecificOutput.additionalContext` is the
  projection, and the record's delivery log gains one entry

#### Scenario: A prompt is submitted

- **WHEN** `UserPromptSubmit` runs for the first time in a served session
- **THEN** the hook prints one JSON object whose `hookSpecificOutput.additionalContext` is the
  projection, and the record's delivery log gains one entry

#### Scenario: Another source starts the session

- **WHEN** `SessionStart` runs with `source` `startup`
- **THEN** the hook prints nothing

#### Scenario: The projection fails

- **WHEN** the projection raises
- **THEN** the hook prints a context naming the failure and the body's path, exits successfully, and
  no delivery is logged

### Requirement: The hooks give the projection the session's directory and the prompt's text

On each delivery the Claude Code, Codex and Hermes hooks SHALL pass the session's current
directory and, when the event carries a prompt, its text into the projection. Claude Code and
Codex SHALL pass the payload's `cwd`, and its `prompt` on `UserPromptSubmit`; a session start that
resumes, clears, compacts or forks SHALL pass `cwd` and no prompt. Hermes SHALL pass the payload's `cwd`
and `extra.user_message` of `pre_llm_call`. A value that is not text SHALL be passed as none.

#### Scenario: A Claude Code prompt

- **WHEN** a Claude Code prompt carries a directory and a prompt naming a path
- **THEN** the projection selects the items that apply to that directory or to that path

#### Scenario: A Claude Code resumed session

- **WHEN** a Claude Code session starts with `resume`, `clear`, `compact` or `fork`
- **THEN** the projection selects by the payload's directory and no prompt text

#### Scenario: A Codex prompt

- **WHEN** a Codex prompt carries a directory and a prompt naming a path
- **THEN** the projection selects the items that apply to that directory or to that path

#### Scenario: A Hermes turn

- **WHEN** Hermes `pre_llm_call` carries a directory and `extra.user_message`
- **THEN** the projection selects the items that apply to that directory or to the paths the message names

## ADDED Requirements

### Requirement: A later prompt brings only what is new

On a prompt of a Claude Code or Codex session that holds the record's projection, the hook SHALL add
only trouble with the ledgers, the session's own messages without a destination, the items that are
new to the session or differ from what it was told, and the held items that left force or apply
elsewhere now. With none of these it SHALL add nothing. When the items do not fit the budget it SHALL
deliver the projection, saying that it replaces the earlier ones and naming what left or changed.

#### Scenario: Nothing new

- **WHEN** a prompt follows a delivery and nothing changed, failed or waits for a destination
- **THEN** the hook prints nothing and the delivery log gains no entry

#### Scenario: An item changed

- **WHEN** an item's words or reading, or the agreement on it, changed since the session was told of it
- **THEN** the next prompt brings that item's lines and not those of unchanged items, and the prompt
  after it does not repeat them

#### Scenario: An item left force

- **WHEN** an item the session holds is done, replaced or withdrawn, or applies elsewhere now
- **THEN** the next prompt names the item and says so, whatever the session's directory

#### Scenario: A new directory or path

- **WHEN** a prompt comes from another directory or names a path, and items apply there that the session
  does not hold
- **THEN** the prompt brings those items once

#### Scenario: A message of another session

- **WHEN** only messages typed in other sessions have no destination
- **THEN** a later prompt does not mention them

#### Scenario: More changes than fit

- **WHEN** the changed items exceed the budget
- **THEN** the prompt brings the projection, with its counts, the items that left and the held items
  that changed

#### Scenario: More departures than one line names

- **WHEN** more items left than one line names
- **THEN** the line counts the rest, and the next prompt names them

### Requirement: What a session holds is known or delivered again

The hook SHALL keep, for each session and agent, what the session was told of its record, and SHALL
clear it at every session start before anything else can fail. On a prompt of a session for which
nothing readable is kept, or what is kept names another record, it SHALL deliver the projection. What
cannot be brought up to date SHALL be dropped.

#### Scenario: A start that delivered nothing

- **WHEN** a session is compacted while the configuration is broken, the record has expired or the
  projection fails, and the cause is gone at the next prompt
- **THEN** that prompt brings the projection

#### Scenario: Two agents with one session id

- **WHEN** Claude Code and Codex sessions share an id
- **THEN** each receives the projection on its own first prompt

### Requirement: A later prompt states trouble with the ledgers

A later prompt SHALL say that the session's last update failed, did not finish, cannot be read, or is
older than the session's previous prompt, each time until an update succeeds; and SHALL say what is
left to read when that changed since it was last told.

#### Scenario: A failed update

- **WHEN** the session's last ledger update failed
- **THEN** each prompt says so until an update succeeds

#### Scenario: A turn whose end stored nothing

- **WHEN** no update ran after the session's previous prompt
- **THEN** the prompt says that what was said since is not stored yet
