## MODIFIED Requirements

### Requirement: An existing record imports its body once

`symphron record import --record NAME` SHALL import the body of a declared, in-force record: save
its original bytes read-only as `body.before-items.md`, append version 1 of each item and each
reading, write the generated body and update the declared hash. It SHALL refuse an existing
ledger, saved original, or unreadable body, writing nothing.

#### Scenario: A record with a Markdown body

- **WHEN** `record import` runs on a record whose body holds items
- **THEN** the items ledger holds version 1 of each item, the readings ledger holds their
  readings, `body.before-items.md` holds the original bytes read-only, and the body is the
  generated text

#### Scenario: A record already imported

- **WHEN** `record import` runs on a record whose items ledger exists
- **THEN** it is refused and neither ledger nor body changes

#### Scenario: A body the grammar refuses

- **WHEN** the body has a heading or field the grammar does not know
- **THEN** the import is refused naming the line and nothing is written

#### Scenario: A failure after the first append

- **WHEN** the import fails after its first append
- **THEN** the body is put back in step with the ledger before the error is raised

#### Scenario: A record not imported

- **WHEN** `record status` or the projection runs on a record without an items ledger
- **THEN** the status reports the missing ledger naming `record import`, and the projection fails
  naming it
