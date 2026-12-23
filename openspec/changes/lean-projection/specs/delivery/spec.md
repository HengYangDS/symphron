## MODIFIED Requirements

### Requirement: A projection states its times in the host's local time

Each delivery hook SHALL put in the context the time it was made, in the host's local time with its UTC
offset, saying on a prompt that the message arrived then, and SHALL state the times of the ledgers in the
same form and those of listed messages without the offset, while the ledgers, the status and the
delivery log keep their times in UTC. The time of an update that went well SHALL not be stated.

#### Scenario: A prompt

- **WHEN** a prompt of a served session brings a projection (Claude Code or Codex
  `UserPromptSubmit`, Hermes `pre_llm_call`)
- **THEN** the context says that the turn's message arrived at the hook's time, written as the local
  date, time and UTC offset

#### Scenario: A resumed or compacted session

- **WHEN** Claude Code or Codex receives a projection at a session start
- **THEN** the first line says when the projection was made, in the same form, and that it replaces
  every earlier projection

#### Scenario: The ledger update

- **WHEN** an update failed or has not finished, or none ran since the session's previous prompt
- **THEN** the line on the ledgers states the time of the last one in the host's local time with its offset, and the status
  file keeps it in UTC

#### Scenario: A status time the hook did not stamp

- **WHEN** the status holds a time that is not in the hook's stamp form, or one the local clock
  cannot show
- **THEN** the status line shows it as stored, and the projection is still made

### Requirement: A later prompt states trouble with the ledgers

A later prompt SHALL say that the session's last update failed, did not finish or cannot be read, or that
a turn ended without one, each time until an update succeeds; and SHALL say what is left to read when
that changed since it was last told. Where the client's criteria name the entry that ends a turn, a turn
counts as ended only when the session's record holds that entry after the session's previous prompt; for
other clients every prompt counts as following an ended turn.

#### Scenario: A failed update

- **WHEN** the session's last ledger update failed
- **THEN** each prompt says so until an update succeeds

#### Scenario: A turn whose end stored nothing

- **WHEN** no update ran after the session's previous prompt
- **THEN** the prompt says that no update ran in this session since, and that what was said may not be stored

#### Scenario: A message that arrives during a turn

- **WHEN** a Claude Code prompt arrives while the turn of the previous prompt still runs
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

- **WHEN** only messages typed in other sessions have no destination, and the session was told their count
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

#### Scenario: A projection without room for the waiting messages

- **WHEN** a projection leaves out the section on messages without a destination
- **THEN** the session's next prompt lists them all, those listed before that projection too, with the
  count of other sessions' messages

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

### Requirement: The Claude Code hook updates the ledgers at the end of each turn

At the end of each turn the Claude Code hook SHALL store what is new in the session records of the sessions the record serves, reading each from where the previous update stopped, and SHALL keep the time and outcome of the update, what remains to be read, and the control questions whose call has no result yet, beside the ledgers.

#### Scenario: A turn ends

- **WHEN** a turn of a served session ends
- **THEN** the new words and questions of its record are stored and the update is recorded as successful with its time

#### Scenario: A second turn ends

- **WHEN** a turn ends after an update that read the session's record to its end
- **THEN** only the lines written since are read, and the words and questions they hold are stored

#### Scenario: A record rewritten since the last update

- **WHEN** the session's record is shorter than where the last update stopped, or its last line read then is no longer the same
- **THEN** the record is read again from its start and nothing already stored is stored twice

#### Scenario: A line still being written

- **WHEN** the record ends in a line without its line feed
- **THEN** that line is left for a later update and is not reported as unreadable

#### Scenario: A question whose control call has no result yet

- **WHEN** an update stops after an assistant record whose control call has no result yet
- **THEN** its questions are stored by the update that reads the result, with the positions a whole read gives, and not at all if the call was refused before it was shown

#### Scenario: The other sessions of the record

- **WHEN** a turn ends and the record's `sessions` name, or the record has read before, other session records that hold lines not yet read
- **THEN** after the turn's own session those records are read from where they stopped, or from their start, and their words and questions are stored under their own sessions

#### Scenario: A named session whose record is not found

- **WHEN** a session the record names has no record beside the current one and none the update read before
- **THEN** the status names that session and nothing is read for it

#### Scenario: The record cannot be read

- **WHEN** a session record the update reads has a shape the extraction or the question log does not know, or a line that is not readable JSON
- **THEN** nothing the update read from that record is stored, its place does not move, the other session records are still read, the failure is recorded beside the ledgers naming the record, and the next projection says that the update failed and why

#### Scenario: The session's own record is not there

- **WHEN** the record a turn's end names for its session is not there
- **THEN** the update is recorded as failed, naming the path

#### Scenario: A session the record no longer names

- **WHEN** a record that names sessions no longer names one it read before
- **THEN** that session's record is not continued

#### Scenario: An update stopped before it finished

- **WHEN** an update is stopped from outside after it started
- **THEN** its status still says it started and has not finished, and the next projection says so

#### Scenario: An update that reaches its time limit

- **WHEN** reading and storing take longer than the update's limit, which is the hook's declared timeout less a declared allowance
- **THEN** what was stored stays stored, the place read from moves only past what was all stored, the status says how much remains, and the next turn's end continues

#### Scenario: Two sessions share a record

- **WHEN** two sessions listed by one record end turns, one update failing and the other succeeding
- **THEN** the next projection of the session whose update failed says so, and the other session's
  does not

#### Scenario: A control question waiting for its call result is counted

- **WHEN** an update ends with a control question whose call has no result yet
- **THEN** the status counts that question, and the next projection says how many questions wait for their result
