## MODIFIED Requirements

### Requirement: The Claude Code hook serves only the sessions it is configured for

The Claude Code hook SHALL act only for a session whose working directory lies inside the scope of a
record in the person's configuration, or that a record names while it also declares a scope, and
only until that record's end date. A record names a session when its `sessions` list the session's
id or its `conversations` list the conversation id the client states for the session, in a client
the host started rather than one another client started.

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

- **WHEN** a record's `conversations` list an id, and a client the host started states that id for a
  session whose own id the record does not list
- **THEN** the hook serves the session

#### Scenario: A client started by a client of the conversation

- **WHEN** a record's `conversations` list an id the client states for a session whose own id the
  record does not list, and the client process running the hook holds, in its own environment, the
  variable the client sets only in the processes it starts
- **THEN** the hook does not serve the session, logs no delivery and reads nothing

#### Scenario: A client process whose environment cannot be read

- **WHEN** a record's `conversations` list an id the client states for a session, and the client
  process's environment cannot be read or its process id is not a number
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
