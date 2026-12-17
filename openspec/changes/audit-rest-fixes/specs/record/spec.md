## MODIFIED Requirements

### Requirement: A record is created by the product

`symphron record init` SHALL write a record's declaration, create its ledgers folder, and print the
record's name, its body's path, its scope, its session ids and its conversation ids, without copying
the body and without changing its bytes. It SHALL require a scope, a session id or a conversation id.
It SHALL check the complete resulting configuration before writing any file; a refused check SHALL
leave the configuration and any adoption note as they were.

#### Scenario: A new record over an existing body

- **WHEN** `record init --body PATH --scope DIR` runs over a Markdown body the person already keeps
- **THEN** the declaration names the body by its absolute path and the scope, the ledgers folder
  exists, and the body's bytes and modification time are unchanged

#### Scenario: A new record narrowed to sessions with no scope

- **WHEN** `record init --body PATH --session ID` runs with no `--scope`
- **THEN** the declaration names the body and the session, and the record serves exactly that session

#### Scenario: A new record narrowed to a conversation

- **WHEN** `record init --body PATH --conversation ID` runs with no `--scope`
- **THEN** the declaration lists the id under `conversations`, and the record serves each session
  whose client states that conversation id

#### Scenario: Neither scope nor session

- **WHEN** `record init --body PATH` runs with no `--scope`, no `--session` and no `--conversation`
- **THEN** the command stops with an error and writes nothing

#### Scenario: A session another record serves

- **WHEN** a session or conversation id given to `record init` is listed by a record in force
- **THEN** the command refuses, naming that record, and writes nothing

#### Scenario: A declared budget

- **WHEN** `record init` runs with `--budget N`
- **THEN** the declaration names the budget and the projection keeps within it

#### Scenario: A body that cannot be used

- **WHEN** the body path is not absolute or cannot be read
- **THEN** the command stops with an error naming the path and writes nothing

#### Scenario: A scope another record holds

- **WHEN** the scope is inside another record's scope or holds it
- **THEN** the command refuses, naming both records, and writes nothing

#### Scenario: A name whose ledgers folder another record already holds

- **WHEN** the chosen name's default ledgers folder is the ledgers a declared record names
- **THEN** the command refuses naming both records, the configuration and the record's adoption note
  hold what they held before, and the ledgers folder is not created

## ADDED Requirements

### Requirement: A store refuses an entry the state computation refuses

The words store and the question store SHALL check every entry they are about to append with the
agreement state computation's own entry checks: each required field present with its type, a hash
that is the hash of the text, and a time with a zone. A refused entry SHALL raise the computation's
fault naming the entry, and no line of that batch SHALL be written.

#### Scenario: A message whose time has no zone

- **WHEN** a message whose timestamp carries no zone is stored in the words ledger
- **THEN** the store raises the state fault naming the entry and writes no line

#### Scenario: A question whose time has no zone

- **WHEN** a logged question whose timestamp carries no zone is stored in the question ledger
- **THEN** the store raises the state fault naming the entry and writes no line
