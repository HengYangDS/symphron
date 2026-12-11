## MODIFIED Requirements

### Requirement: The Claude Code hook serves only the sessions it is configured for

The Claude Code hook SHALL act only for a session whose working directory lies inside the scope of a
record in the person's configuration, or that a record names while it also declares a scope, and
only until that record's end date. A record names a session when its `sessions` list the session's
id or its `conversations` list the conversation id the client states for the session.

#### Scenario: A session not listed

- **WHEN** the hook runs for a session no record lists and whose working directory lies inside no
  record's scope
- **THEN** it prints nothing and changes nothing

#### Scenario: A session inside a scope

- **WHEN** the hook runs for a session whose working directory lies inside a record's scope, before
  that record's end date
- **THEN** it serves the session as this capability states

#### Scenario: A session outside every scope

- **WHEN** the hook runs for a session whose working directory lies inside no record's scope and no
  record names it
- **THEN** it prints nothing and changes nothing

#### Scenario: A record with session ids and no scope

- **WHEN** a record names the session and declares no scope
- **THEN** the hook serves the session, as a declaration written before scopes existed does

#### Scenario: A conversation continued under a new session id

- **WHEN** a record's `conversations` list an id, and the client states that id for a session whose
  own id the record does not list
- **THEN** the hook serves the session

#### Scenario: A session whose client states no conversation id

- **WHEN** the client states no conversation id for a session
- **THEN** the session is named only by its own id

#### Scenario: A record past its end date

- **WHEN** the hook runs after the end date of the record that would serve the session
- **THEN** it prints nothing and changes nothing

#### Scenario: A configuration that cannot be used

- **WHEN** the configuration cannot be read or parsed, or a record lacks an absolute body path or an
  end date written as a date, or two records share a name or ledgers, or two records' scopes overlap,
  or one session or one conversation is listed by two records in force
- **THEN** on a prompt or a session start the hook tells the person, naming the configuration and the
  fault, and serves no session; at the end of a turn it prints nothing; nothing is written

### Requirement: The Claude Code hook updates the ledgers at the end of each turn

At the end of each turn the Claude Code hook SHALL store what is new in the session records of the
sessions the record serves, reading each from where the previous update stopped, and SHALL keep the
time and outcome of the update, and what remains to be read, beside the ledgers.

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
- **THEN** each session's next projection states the outcome of that session's own last update
