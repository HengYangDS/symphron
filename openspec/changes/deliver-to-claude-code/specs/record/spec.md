## ADDED Requirements

### Requirement: Storing words scans only what is new

Storing words SHALL send to the secret scanner only messages not stored yet and stored messages from which something was redacted.

#### Scenario: A batch stored again

- **WHEN** a batch is stored again with one new message
- **THEN** only the new message and any stored message that held a secret are scanned

#### Scenario: A store stopped at its deadline

- **WHEN** storing words is given a deadline that passes before every new message is scanned
- **THEN** the messages scanned by then are stored and the store reports how many were stored and how many wait

### Requirement: A reader sees whole appends only

Reading a ledger SHALL return the entries its head commits and nothing after them; the next append SHALL set aside bytes left after the committed entries before it writes.

#### Scenario: An append interrupted before its head

- **WHEN** lines were appended to a ledger but its head was not written
- **THEN** readers see the entries of the last whole append, verification reports the lines after the head, and the next append moves those lines to a file beside the ledger and continues the chain

#### Scenario: A ledger whose head is gone

- **WHEN** a ledger has lines but no head
- **THEN** reading and appending report a fault

### Requirement: A writer waits for the lock only so long

Appending SHALL give up with an error when another writer holds the ledger's lock longer than the configured wait.

#### Scenario: A lock held too long

- **WHEN** another process holds a ledger's lock beyond the wait
- **THEN** the append fails without writing, within about the wait

### Requirement: Reading versions are numbered under the lock

A new version of a reading SHALL be numbered from the entries read under the readings ledger's lock, so that two projections at once store one version of the same text.

#### Scenario: Two projections store the same new reading

- **WHEN** a projection finds a reading already stored by another between its own read and its append
- **THEN** it stores nothing

### Requirement: The projection's work grows with the body, not with its square

The projection SHALL compute each item's lines once and fit the budget from their lengths.

#### Scenario: A large body

- **WHEN** a body of three thousand items is projected into the default budget
- **THEN** the projection takes well under the prompt hook's timeout
