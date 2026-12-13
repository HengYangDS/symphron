## ADDED Requirements

### Requirement: A conversation id names only the sessions of the client the host started

The Claude Code hook SHALL take the conversation id the client states as naming the session only
when the client process that runs the hook was not itself started by a client process, as that
process's own environment states. When that environment cannot be read, the conversation id names
the session.

#### Scenario: A client the host started

- **WHEN** a record's `conversations` list the id the client states for a session, and the client
  process running the hook lacks, in its own environment, the variable the client sets only in the
  processes it starts
- **THEN** the hook serves the session

#### Scenario: A client started by a client of the conversation

- **WHEN** a record's `conversations` list the id the client states for a session whose own id the
  record does not list, and the client process running the hook holds that variable in its own
  environment
- **THEN** the hook does not serve the session and logs no delivery

#### Scenario: A client process whose environment cannot be read

- **WHEN** a record's `conversations` list the id the client states for a session, and the client
  process's environment cannot be read
- **THEN** the hook serves the session
