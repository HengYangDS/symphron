## MODIFIED Requirements

### Requirement: `record render` rewrites the body from the ledger

`symphron record render --record NAME` SHALL write the generated body again from the items ledger
and the latest readings, replacing any hand edit, and update the declared hash.

#### Scenario: A body edited by hand

- **WHEN** `record render` runs on a record whose body differs from the rendered ledger text
- **THEN** the body equals the rendered text and its hash matches the declared hash

## ADDED Requirements

### Requirement: `record render` keeps the body it replaces

When the body differs from the generated text, `symphron record render` SHALL first keep its bytes
beside the ledgers as `body.replaced-<first 12 digits of their SHA-256>.md` and SHALL print that
path, also when a later step fails.

#### Scenario: A hand edit is kept

- **WHEN** `record render` runs on a record whose body differs from the rendered ledger text
- **THEN** the printed file beside the ledgers holds the replaced bytes

#### Scenario: Nothing to keep

- **WHEN** `record render` runs on a record whose body is missing or equals the rendered ledger text
- **THEN** the body equals the rendered text and no file is kept

#### Scenario: The body cannot be kept

- **WHEN** `record render` runs on a body that cannot be read, or on an edited one whose copy beside
  the ledgers cannot be written
- **THEN** the command refuses and the body is unchanged

#### Scenario: A failure after the body is kept

- **WHEN** `record render` has kept an edited body and the declared hash cannot be written
- **THEN** the refusal prints the kept file's path

### Requirement: The projection says how an item is changed

The projection's header SHALL state that the body is generated and that items are changed only with
`symphron item`.

#### Scenario: Any projection

- **WHEN** a record is projected
- **THEN** its header names `symphron item` as the only way to change an item
