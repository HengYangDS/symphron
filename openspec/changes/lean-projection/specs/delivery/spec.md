## MODIFIED Requirements

### Requirement: A projection states its times in the host's local time

Each delivery hook SHALL put in the context the time it was made, in the host's local time with its UTC
offset, saying on a prompt that the message arrived then, and SHALL state other times in the same form,
while the ledgers, the status and the delivery log keep their times in UTC. The time of an update that
went well SHALL not be stated.

#### Scenario: A prompt

- **WHEN** a prompt of a served session brings a projection (Claude Code or Codex
  `UserPromptSubmit`, Hermes `pre_llm_call`)
- **THEN** the context says that the turn's message arrived at the hook's time, written as the local
  date, time and UTC offset

#### Scenario: A resumed or compacted session

- **WHEN** Claude Code or Codex receives a projection at a session start
- **THEN** the line saying earlier projections are replaced stays first, and the next line says when
  the projection was made, in the same form

#### Scenario: The ledger update

- **WHEN** the ledgers of the session were updated, or an update failed or has not finished
- **THEN** the status line states that time in the host's local time with its offset, and the status
  file keeps it in UTC

#### Scenario: A status time the hook did not stamp

- **WHEN** the status holds a time that is not in the hook's stamp form, or one the local clock
  cannot show
- **THEN** the status line shows it as stored, and the projection is still made

### Requirement: A later prompt states trouble with the ledgers

A later prompt SHALL say that the session's last update failed, did not finish or cannot be read, or that
a turn ended without one, each time until an update succeeds; and SHALL say what is left to read when
that changed since it was last told. Where the client's criteria name the entry that ends a turn, a turn
counts as ended only when the session's record holds that entry after the session's previous prompt.

#### Scenario: A failed update

- **WHEN** the session's last ledger update failed
- **THEN** each prompt says so until an update succeeds

#### Scenario: A turn whose end stored nothing

- **WHEN** no update ran after the session's previous prompt
- **THEN** the prompt says that what was said since is not stored yet

#### Scenario: A message that arrives during a turn

- **WHEN** a prompt arrives while the turn of the previous prompt still runs
- **THEN** nothing is said of the ledgers

### Requirement: A later prompt brings only what is new

On a prompt of a Claude Code or Codex session that holds the projection, the hook SHALL add only
trouble with the ledgers, the session's messages without a destination that it was not told of, the
items it does not hold as they are, and the held items that left force or apply elsewhere now. With
none of these it SHALL add nothing. When the items do not fit the budget it SHALL deliver the
projection, saying that it replaces the earlier ones and naming what left or changed.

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

#### Scenario: A message that still waits

- **WHEN** a message was listed as without a destination and still has none at the next prompt
- **THEN** that prompt does not list it again, and the next projection does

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

- **WHEN** the projection left out items or exceeded its budget
- **THEN** the hook also returns a short message for the person naming the count
