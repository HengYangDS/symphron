## MODIFIED Requirements

### Requirement: A later prompt states trouble with the ledgers

A later prompt SHALL say that the session's last update failed, ran past its time limit or cannot be read,
or that a turn ended without one, each time until an update succeeds; and SHALL say what is left to read
when that changed. Where the client's criteria name the entry that ends a turn, a turn counts as ended only
when the session's record holds that entry after the previous prompt; for other clients every prompt counts
as following an ended turn.

#### Scenario: A failed update

- **WHEN** the session's last ledger update failed
- **THEN** each prompt says so until an update succeeds

#### Scenario: A turn whose end stored nothing

- **WHEN** no update ran after the session's previous prompt
- **THEN** the prompt says that no update ran in this session since, and that what was said may not be stored

#### Scenario: A message that arrives during a turn

- **WHEN** a Claude Code prompt arrives while the turn of the previous prompt still runs
- **THEN** nothing is said of the ledgers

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
- **THEN** its status still says it started and has not finished, and the first prompt after the update's
  time limit says so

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

## ADDED Requirements

### Requirement: A turn that did not end well is stored too

The hooks SHALL update the ledgers at the end of a turn whichever way it ended, on every event by which the
client states one: for Claude Code `Stop`, `StopFailure` and `Interrupt`, for Codex `Stop` and `Interrupt`,
for Hermes `post_llm_call` and `on_session_end`. A second event of one turn SHALL store nothing twice.

#### Scenario: A turn that ends in an API error

- **WHEN** Claude Code runs `StopFailure` for a served session
- **THEN** what the person typed in the turn is stored, and the hook prints nothing

#### Scenario: A turn that the person interrupts

- **WHEN** Claude Code or Codex runs `Interrupt` for a served session
- **THEN** what the person typed in the turn is stored, and the hook prints nothing

#### Scenario: A Hermes turn without an answer

- **WHEN** Hermes runs `on_session_end` after a turn for which it did not run `post_llm_call`
- **THEN** what the person typed in the turn is stored

#### Scenario: A Hermes turn that was stored already

- **WHEN** Hermes runs `on_session_end` after `post_llm_call` of the same turn stored its words
- **THEN** each message of the turn is stored once

#### Scenario: The mark of an interruption

- **WHEN** the client writes into the session's record that a turn was interrupted, as a message of the user's
  role
- **THEN** the mark is left out and the messages around it are stored

#### Scenario: A message right after an interruption

- **WHEN** a prompt arrives while the update of the interrupted turn is within its time limit
- **THEN** the prompt says nothing of it, and a later prompt says that it did not finish if it did not
