## ADDED Requirements

### Requirement: A Hermes conversation has the directory its store states

The Hermes hook SHALL take a conversation's working directory from the client's session store, because
the client runs the hooks of all conversations in one process and states that process's directory. The
payload's directory SHALL count only when the store cannot be read or holds no row for the session.

#### Scenario: A payload that names the client's own directory

- **WHEN** the store states a directory inside a record's scope and the payload names the client's own
- **THEN** the hook serves the session, the projection selects the items of the stored directory, and the
  end of the turn stores the session's words

#### Scenario: A session without a directory

- **WHEN** the store holds the session's row and states no directory, as for a messaging channel
- **THEN** only a record that names the session serves it, and no line says that a directory is not covered

#### Scenario: No row or no store

- **WHEN** the store cannot be read, has no such column or holds no row for the session
- **THEN** the payload's directory decides
