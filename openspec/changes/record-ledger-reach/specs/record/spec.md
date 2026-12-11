## MODIFIED Requirements

### Requirement: A record is created by the product

`symphron record init` SHALL write a record's declaration, create its ledgers folder, and print the
record's name, its body's path, its scope and its session ids, without copying the body and without
changing its bytes. It SHALL require a scope, a session id, or both.

#### Scenario: A new record over an existing body

- **WHEN** `record init --body PATH --scope DIR` runs over a Markdown body the person already keeps
- **THEN** the declaration names the body by its absolute path and the scope, the ledgers folder
  exists, and the body's bytes and modification time are unchanged

#### Scenario: A new record narrowed to sessions with no scope

- **WHEN** `record init --body PATH --session ID` runs with no `--scope`
- **THEN** the declaration names the body and the session, and the record serves exactly that session

#### Scenario: Neither scope nor session

- **WHEN** `record init --body PATH` runs with no `--scope` and no `--session`
- **THEN** the command stops with an error and writes nothing

#### Scenario: A declared budget

- **WHEN** `record init` runs with `--budget N`
- **THEN** the declaration names the budget and the projection keeps within it

#### Scenario: A body that cannot be used

- **WHEN** the body path is not absolute or cannot be read
- **THEN** the command stops with an error naming the path and writes nothing

#### Scenario: A scope another record holds

- **WHEN** the scope is inside another record's scope or holds it
- **THEN** the command refuses, naming both records, and writes nothing
