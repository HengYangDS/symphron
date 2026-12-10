## MODIFIED Requirements

### Requirement: The Claude Code hook serves only the sessions it is configured for

The Claude Code hook SHALL act only for a session whose working directory lies inside the scope of a
record in the person's configuration, or that a record names while it also declares a scope, and
only until that record's end date.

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

#### Scenario: A record past its end date

- **WHEN** the hook runs after the end date of the record that would serve the session
- **THEN** it prints nothing and changes nothing

#### Scenario: A configuration that cannot be used

- **WHEN** the configuration cannot be read or parsed, or a record lacks an absolute body path or an
  end date written as a date, or two records share a name or ledgers, or two records' scopes overlap,
  or one session is listed by two records in force
- **THEN** on a prompt or a session start the hook tells the person, naming the configuration and the
  fault, and serves no session; at the end of a turn it prints nothing; nothing is written

### Requirement: The Hermes hook serves only the sessions it is configured for

The Hermes hook SHALL act only for a session whose working directory lies inside the scope of a
record in the person's configuration, or that a record names while it also declares a scope, and
only until that record's end date.

#### Scenario: A session not listed

- **WHEN** the hook runs for a session id no record lists and whose working directory lies inside no
  record's scope
- **THEN** it prints nothing and exits successfully

#### Scenario: A session inside a scope

- **WHEN** `pre_llm_call` runs for a session whose working directory lies inside a record's scope
- **THEN** the hook serves it as this capability states

#### Scenario: A session outside every scope

- **WHEN** the hook runs for a session whose working directory lies inside no record's scope and no
  record names it
- **THEN** it prints nothing and writes no delivery log

#### Scenario: A record past its end date

- **WHEN** the only record that would serve the session ended before today
- **THEN** the hook prints nothing and writes no delivery log

### Requirement: The Codex hook serves only the sessions it is configured for

The Codex hook SHALL act only for a session whose working directory lies inside the scope of a record
in the person's configuration, or that a record names while it also declares a scope, and only until
that record's end date.

#### Scenario: A session not listed

- **WHEN** the hook runs for a session id no record lists and whose working directory lies inside no
  record's scope
- **THEN** it prints nothing and exits successfully

#### Scenario: A session inside a scope

- **WHEN** the hook runs for a session whose working directory lies inside a record's scope
- **THEN** it serves the session as this capability states

#### Scenario: A session outside every scope

- **WHEN** the hook runs for a session whose working directory lies inside no record's scope and no
  record names it
- **THEN** it prints nothing and exits successfully

#### Scenario: A record past its end date

- **WHEN** the only record that would serve the session ended before today
- **THEN** it prints nothing and writes no delivery log

## ADDED Requirements

### Requirement: A session start outside every scope says so

On a session start whose working directory lies inside no record's scope, an agent the person has
enabled SHALL receive one line saying that no record covers the directory and naming the check
command, and the hook SHALL write no delivery.

#### Scenario: A session started elsewhere

- **WHEN** a session starts in a directory inside no record's scope, for an agent the person enabled
- **THEN** the hook returns one line naming the directory and the check command, and logs no
  delivery

#### Scenario: A session started inside a scope

- **WHEN** a session starts inside a record's scope
- **THEN** no such line is returned, and the projection is delivered as this capability states
