## MODIFIED Requirements

### Requirement: The Hermes hook serves only the sessions it is configured for

The Hermes hook SHALL act only for a session whose working directory lies inside the scope of a
record in the person's configuration, that a record names while it also declares a scope, or whose
private chat a record names, and only until that record's end date.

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

### Requirement: A Hermes conversation has the directory its store states

The Hermes hook SHALL take a conversation's working directory from the client's session store, because
the client runs the hooks of all conversations in one process and states that process's directory. The
payload's directory SHALL count only when there is no store, no such column or no row for the session.

#### Scenario: A payload that names the client's own directory

- **WHEN** the store states a directory inside a record's scope and the payload names the client's own
- **THEN** the hook serves the session, the projection selects the items of the stored directory, and the
  end of the turn stores the session's words

#### Scenario: A session without a directory

- **WHEN** the store holds the session's row and states no directory, as for a messaging channel
- **THEN** only a record that names the session and declares no scope, or that names its chat, serves it; when
  there is none and a record declares a scope or a chat, the first turn says that no directory is known and
  nothing said is stored

#### Scenario: No row or no store

- **WHEN** there is no store, or it has no such column or holds no row for the session
- **THEN** the payload's directory decides

#### Scenario: A store that cannot be read

- **WHEN** the store is there and is locked, damaged or holds a value that is not text
- **THEN** a record that names the session and declares no scope still serves it; otherwise, when a record
  declares a scope, the turn begins with a line naming the failure and nothing is projected

## ADDED Requirements

### Requirement: The Hermes hook serves a named private chat

For a session to which the store states no directory, the Hermes hook SHALL serve the record in force that
names its chat, when the chat is a private one on a channel the criteria list: the store states `dm` and
the person's id as the chat's. The projection SHALL hold only the items that apply everywhere.

#### Scenario: A named private chat

- **WHEN** a turn begins and ends in a private chat that a record names
- **THEN** the projection is put in front of the model, and what the person typed is stored

#### Scenario: A new session of the chat

- **WHEN** the chat goes on under another session id
- **THEN** it is served as before

#### Scenario: Items of a project

- **WHEN** the record holds items that apply to a project alone, whatever path the message names
- **THEN** the projection counts them and shows none of them

#### Scenario: Another chat or a group

- **WHEN** the session belongs to a chat that no record names, or to a group that a record names
- **THEN** it is not served, and nothing of it is stored

#### Scenario: A configuration that cannot be used

- **WHEN** the configuration holds a fault and a turn begins in any Hermes conversation
- **THEN** the line there says that no record is projected, and names neither the fault, the file, a chat nor
  a command
