## MODIFIED Requirements

### Requirement: `record render` rewrites the body from the ledger

`symphron record render --record NAME` SHALL write the generated body again from the items ledger
and the latest readings, replacing any hand edit, and update the declared hash. When the body it
replaces differs from the generated text, the command SHALL first keep that body's bytes beside the
ledgers as `body.replaced-<first 12 digits of their SHA-256>.md` and print the file's path. When the
copy cannot be written, the command SHALL refuse and leave the body.

#### Scenario: A body edited by hand

- **WHEN** `record render` runs on a record whose body differs from the rendered ledger text
- **THEN** the body equals the rendered text and its hash matches the declared hash, and the printed
  file beside the ledgers holds the replaced bytes

#### Scenario: Nothing to keep

- **WHEN** `record render` runs on a record whose body is missing or equals the rendered ledger text
- **THEN** the body equals the rendered text and no file is kept

#### Scenario: The copy cannot be written

- **WHEN** `record render` runs on an edited body and the copy beside the ledgers cannot be written
- **THEN** the command refuses and the edited body is unchanged

## ADDED Requirements

### Requirement: The projection says how an item is changed

The projection's header SHALL state that the body is generated and that items are changed only with
`symphron item`.

#### Scenario: Any projection

- **WHEN** a record is projected
- **THEN** its header names `symphron item` as the only way to change an item
