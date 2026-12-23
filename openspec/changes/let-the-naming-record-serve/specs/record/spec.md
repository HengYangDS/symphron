## ADDED Requirements

### Requirement: The record that names a session serves it

When two records in force would serve one session and one of them alone names it, by its session id or its
conversation id, that one SHALL serve it. Two that both name it SHALL be a fault.

#### Scenario: A session named by one record inside the scope of another

- **WHEN** a record without a scope names the session, and the session works inside another record's scope
- **THEN** the naming record is projected there and stores what is said, and the other does neither

#### Scenario: The naming record has ended

- **WHEN** the record that names the session is past its end date
- **THEN** the record whose scope holds the directory serves the session

#### Scenario: A session id and a conversation id

- **WHEN** one record names the session's id and another the conversation's
- **THEN** the hook tells the fault, naming both records, and serves neither
