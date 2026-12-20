## ADDED Requirements

### Requirement: The generated body writes an item's fields in a fixed order

The generated body SHALL write an item's fields as `Words`, `Reading`, `Relations`, `Applies to`,
then the other labels in label order, whatever order the entry's fields are held in. The body a
write produces SHALL equal the text generated from the ledger read back.

#### Scenario: Fields held out of label order

- **WHEN** an item's fields are held in an order other than label order
- **THEN** the generated body writes `Words`, `Reading`, `Relations`, `Applies to`, then the other
  labels in label order

#### Scenario: Importing a body whose fields are out of label order

- **WHEN** `record import` imports a body whose item lists `Context`, `History`, `Carrier` and
  `Plan` in that order
- **THEN** the written body equals the text generated from the items ledger read back, and
  `record status` reports no changed body

#### Scenario: A field added before an existing label

- **WHEN** `item change` adds a field label that sorts before an existing label
- **THEN** the written body equals the text generated from the items ledger read back
