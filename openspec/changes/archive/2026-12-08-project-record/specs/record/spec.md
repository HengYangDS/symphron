## ADDED Requirements

### Requirement: A record body is read by its grammar

The body reader SHALL return each item of a record body with its identifier, level, effect state and labelled fields, and SHALL stop with an error on a heading or field it cannot read.

#### Scenario: An item with its fields

- **WHEN** a body holds an item heading with an identifier, a level and a state, followed by labelled fields
- **THEN** the item is returned with those values and each field's text

#### Scenario: A heading the grammar does not know

- **WHEN** a heading of item depth, whatever space follows its marks, does not have an identifier, a known level and a known state
- **THEN** reading stops with an error naming the line

#### Scenario: An identifier or a grammar field given twice

- **WHEN** two items share an identifier, or one item gives its words, reading or relations twice, or gives an empty reading
- **THEN** reading stops with an error naming the line

#### Scenario: A body that is not text

- **WHEN** the body is not UTF-8 text
- **THEN** reading stops with an error

### Requirement: Readings in the body are kept as versions

Each run SHALL store an item's reading as a new version in the readings ledger when its text differs from the latest stored version, and SHALL store nothing when it is the same.

#### Scenario: A reading seen for the first time

- **WHEN** an item's reading has no stored version
- **THEN** it is stored as version 1 with the time it was first seen

#### Scenario: A reading edited in the body

- **WHEN** an item's reading text differs from its latest stored version
- **THEN** it is stored as the next version and the earlier versions stay

#### Scenario: A reading unchanged

- **WHEN** an item's reading text equals its latest stored version
- **THEN** nothing is stored

### Requirement: A quote is the person's words only on evidence

A quote in an item's words SHALL count as the person's words only when it is a verbatim part of a stored message whose origin is the person's own words or a control reply.

#### Scenario: A quote found in the person's own words

- **WHEN** a quote is a verbatim part of a stored message of the person's own words
- **THEN** it is verified, citing that message's record and, for one answer of a form, its question

#### Scenario: A quote found only in words of pending origin

- **WHEN** a quote is found only in stored messages whose origin is pending or relayed
- **THEN** it is not verified

#### Scenario: A quote found nowhere

- **WHEN** a quote is not a verbatim part of any stored message
- **THEN** it is not verified

### Requirement: The projection separates basis from what is to be confirmed

The projection SHALL show verified quotes and confirmed readings as basis, and every other reading, with its state, and every unverified quote as to be confirmed.

#### Scenario: A confirmed reading

- **WHEN** an item's latest reading version is confirmed
- **THEN** the reading is shown as basis

#### Scenario: A reading not yet confirmed

- **WHEN** an item's latest reading version is in any state other than confirmed
- **THEN** the reading is shown as to be confirmed, labelled with its state

#### Scenario: An unverified quote

- **WHEN** an item's quote is not verified
- **THEN** it is shown as to be confirmed, marked unverified, and never as basis

#### Scenario: A corrected reading

- **WHEN** an item's latest reading version is corrected or void
- **THEN** only the item's words are shown

#### Scenario: A quote inside a gloss

- **WHEN** the note after an item's words holds a quote
- **THEN** the note is not shown, and the quote is shown only by its own verification

#### Scenario: A reading cut to its first sentence

- **WHEN** a reading has more than one sentence
- **THEN** its first sentence is shown followed by a mark that the rest was cut

#### Scenario: The header names its source

- **WHEN** a projection is made
- **THEN** its first line names the body and the hash of its text

### Requirement: The projection keeps within its budget without losing what must not be cut

The projection SHALL keep within its character budget, SHALL never cut an item of a never-cut class, and SHALL say in its header how many items were shortened and cut.

#### Scenario: Within budget

- **WHEN** the full projection fits the budget
- **THEN** nothing is shortened or cut

#### Scenario: Over budget

- **WHEN** the full projection is over the budget
- **THEN** lines are shortened to their quotes before any item is cut, items are cut from the lowest class first, and the header gives both counts

#### Scenario: An item with no words

- **WHEN** an item has no quoted words
- **THEN** its reading is never shortened away, and if it has no reading either, a line says that no words were recorded

#### Scenario: Never-cut classes over budget

- **WHEN** the items of the never-cut classes alone exceed the budget
- **THEN** all of them are kept, shortened to their quotes, and the header says the budget was exceeded

### Requirement: Evidence of a confirmation holds what was shown

A restatement SHALL bind to a version only when its text holds the version's text, a question-log entry whose text names another version than its fields SHALL stop the computation, and a typed confirmation SHALL not count when another message of the person carries the same moment.

#### Scenario: A restatement without the version's text

- **WHEN** a restatement names a version but does not hold its text
- **THEN** the version is not restated by it

#### Scenario: A question whose text and fields disagree

- **WHEN** a question-log entry's marker names another version than its entry and version fields
- **THEN** the computation stops with an error

#### Scenario: Two messages at one moment

- **WHEN** a typed confirmation shares its time with another message of the person in the same session
- **THEN** it confirms nothing

#### Scenario: A time without a zone

- **WHEN** a ledger entry carries a time without a zone
- **THEN** the computation stops with an error
