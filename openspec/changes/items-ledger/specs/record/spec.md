## ADDED Requirements

### Requirement: Items are kept in an items ledger by version

Each record SHALL keep `items.jsonl` beside its ledgers, one entry per item version. An entry
SHALL hold the item's identifier, version, level, state, every field except `Reading`, the action
(`create`, `change`, `state`, `withdraw`, `split`), its UTC time and writer. The latest version of
an identifier SHALL be in force and earlier versions SHALL stay; versions SHALL start at 1 and
increase by one. An entry of another kind is skipped; a malformed item entry stops the read.

#### Scenario: A new item

- **WHEN** an item is added
- **THEN** the ledger holds version 1 with action `create`, its level and state, its fields, its
  UTC time and its writer

#### Scenario: A later version of an item

- **WHEN** an item's state, level or fields change
- **THEN** the ledger holds the next version of that identifier, the version is in force, and the
  earlier version stays

#### Scenario: A version written twice

- **WHEN** an append would write an identifier and version already in the ledger
- **THEN** it is refused and no line is written

#### Scenario: An entry the reader cannot read

- **WHEN** the ledger holds an item entry lacking its identifier, version, level, state, fields,
  action, time or writer, or holding one of the wrong type
- **THEN** reading stops with an error naming the entry

### Requirement: Item commands validate before appending

`symphron item` SHALL provide `add`, `change`, `read`, `state`, `withdraw` and `split`. Each
command SHALL require a declared record in force and SHALL validate the whole change before
writing; a refusal names the offending value and writes nothing. A new identifier SHALL match
the marker pattern and SHALL be unused. A projected result SHALL state its level's required
fields, checked at write time.

#### Scenario: Adding an item

- **WHEN** `item add` names a new identifier, a level and a state the conventions know, fields and
  a reading
- **THEN** version 1 is appended and the reading is stored as the next reading version

#### Scenario: Adding an item without an identifier or level the conventions know

- **WHEN** `item add` names an identifier the marker cannot name, a level or state outside the
  conventions, or an identifier already written
- **THEN** it is refused naming the value and no line is written

#### Scenario: An item missing a field its level requires

- **WHEN** `item add` or `item change` would leave a projected item without a field its level
  requires, or with a Plan the status rule reports
- **THEN** it is refused naming the defect and no line is written

#### Scenario: Changing a field or level

- **WHEN** `item change` gives a different level or a different value for a stored field
- **THEN** the next version holds the change and the earlier version stays

#### Scenario: Changing the reading

- **WHEN** `item read` gives a non-empty text different from the latest reading version
- **THEN** the next reading version is appended and the item record is not changed

#### Scenario: A reading unchanged

- **WHEN** `item read` gives the text of the latest reading version
- **THEN** it is refused as unchanged and no version is appended

#### Scenario: Changing the state

- **WHEN** `item state` gives a state the conventions know other than `withdrawn`, and a different
  state from the current one
- **THEN** the next item version holds the new state

#### Scenario: Withdrawing an item

- **WHEN** `item withdraw` names an item not already withdrawn
- **THEN** the next item version holds state `withdrawn` with action `withdraw`

#### Scenario: Splitting an item

- **WHEN** `item split` names an item not withdrawn or replaced and two or more new identifiers
- **THEN** one append writes version 1 of each new item with the old item's level, state and
  fields except `Reading`, and the old item's next version with state `replaced`, all with action
  `split`

#### Scenario: The writer of an item change

- **WHEN** an item command has both `--agent` and `--session`, neither, or only one
- **THEN** it records `{"agent", "session"}`, records `{"person": true}`, or is refused

#### Scenario: Referring to an item that does not exist

- **WHEN** `item change`, `read`, `state`, `withdraw` or `split` names an identifier no version
  holds
- **THEN** it is refused naming the identifier and no line is written

### Requirement: The body is generated from the items ledger

The body SHALL be a generated view of the items ledger and the readings ledger: a header comment
naming the item commands, then each item in creation order as a record format 4 heading and its
fields, `Reading` from the latest reading version. After every write the body is replaced
atomically and the declared hash updated. The text SHALL parse back to the same items.

#### Scenario: A command that writes an item

- **WHEN** an item command appends a version
- **THEN** the body holds the generated text for the ledger's current versions and its hash
  matches the declared hash

#### Scenario: An item with a reading

- **WHEN** the latest reading version of a projected item holds a text
- **THEN** the generated body writes it as the item's `Reading` field

#### Scenario: A record with no items

- **WHEN** the ledger holds no items
- **THEN** the generated body is the header alone

### Requirement: A hand edit to the body stops the next command

Before an item command appends, it SHALL compare the body with the text the ledger generates. When
they differ the command SHALL stop, report the first differing lines, append no ledger entry and
leave the body as it is.

#### Scenario: The body edited outside the product

- **WHEN** a line of the body is changed by hand and the person runs an item command
- **THEN** the command stops naming the changed line, the ledger is unchanged and the body keeps
  the hand edit

#### Scenario: The body missing

- **WHEN** the body file is gone and an item command runs
- **THEN** the command stops naming the difference from line 1 and writes nothing

### Requirement: `record render` rewrites the body from the ledger

`symphron record render --record NAME` SHALL write the generated body again from the items ledger
and the latest readings, replacing any hand edit, and update the declared hash.

#### Scenario: A body edited by hand

- **WHEN** `record render` runs on a record whose body differs from the rendered ledger text
- **THEN** the body equals the rendered text and its hash matches the declared hash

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

#### Scenario: A record not imported

- **WHEN** `record status` or the projection runs on a record without an items ledger
- **THEN** the status reports the missing ledger naming `record import`, and the projection fails
  naming it

### Requirement: Readings are kept as versions and written by item commands

The readings ledger SHALL keep each version of a reading once, numbered under the ledger's lock,
and the latest version whose entry is an item identifier SHALL be that item's current reading.
Reading versions SHALL be written by `item add`, `item read` and `record import`; the projection
SHALL NOT store a reading version.

#### Scenario: A reading written by a command

- **WHEN** `item add --reading` or `item read` gives a text different from the latest version
- **THEN** the next version of that entry is stored with the command's UTC time

#### Scenario: A reading unchanged

- **WHEN** the import reads a reading whose text equals the latest stored version
- **THEN** no new version is stored

#### Scenario: A projection

- **WHEN** the projection runs over an item whose reading version is stored
- **THEN** it shows that reading and writes nothing to the readings ledger

### Requirement: The projection reads items from the ledger

The projection SHALL build its items from the items ledger and each item's latest reading
version, and SHALL NOT read or write the body file. Its header's digest SHALL be the hash of the
generated body text. The same separation of basis and to-confirm, budget, shortening and cutting
rules SHALL apply.

#### Scenario: The body deleted

- **WHEN** the projection runs on a record whose items ledger and readings ledger are readable and
  whose body file is missing
- **THEN** the projection is made from the ledger and the record is delivered

#### Scenario: An item changed by a command

- **WHEN** an item's state, level or words change by an item command and the projection runs
- **THEN** the projection reflects the ledger's latest version

## MODIFIED Requirements

### Requirement: A record is created by the product

`symphron record init` SHALL write a record's declaration, create its ledgers folder, import an
existing body or create an empty ledger with `--new`, write the generated body, and print the
record's name, body path, scope, session ids and conversation ids. It SHALL require a scope, a
session id or a conversation id, and SHALL check the complete configuration before writing a file.

#### Scenario: A new record over an existing body

- **WHEN** `record init --body PATH --scope DIR` runs over a Markdown body the person already keeps
- **THEN** the declaration names the body by its absolute path and the scope, the items ledger
  holds version 1 of each item, `body.before-items.md` holds the original bytes read-only, and the
  body is the generated text

#### Scenario: A new empty record

- **WHEN** `record init --body PATH --new --scope DIR` runs with a PATH that does not exist
- **THEN** the declaration names the body, the items ledger is empty, and the body holds the
  generated header alone

#### Scenario: A missing body without --new

- **WHEN** `record init --body PATH --scope DIR` runs and PATH does not exist and `--new` is not
  given
- **THEN** the command stops with an error naming the path and writes nothing

#### Scenario: --new over an existing body

- **WHEN** `record init --body PATH --new --scope DIR` runs and PATH exists
- **THEN** the command stops with an error naming the path and writes nothing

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

- **WHEN** the body path is not absolute, is not UTF-8 text, or holds a heading or field the body
  grammar refuses
- **THEN** the command stops with an error naming the path or line and writes nothing

#### Scenario: A scope another record holds

- **WHEN** the scope is inside another record's scope or holds it
- **THEN** the command refuses, naming both records, and writes nothing

#### Scenario: A name whose ledgers folder another record already holds

- **WHEN** the chosen name's default ledgers folder is the ledgers a declared record names
- **THEN** the command refuses naming both records, the configuration and the record's adoption note
  hold what they held before, and the ledgers folder is not created

### Requirement: A record's state is reported

`symphron record status` SHALL report, for each record, the body's path and declared and current
hashes, item counts by state, the last update's time and outcome, the last delivery's time and
size, the agents reached, and the counts of own typed messages with a destination, without one, and
decided by a rule. Item counts and defects SHALL be read from the items ledger. Two times SHALL be
in host local time with UTC offset; status files and the delivery log keep UTC.

#### Scenario: A record nothing has served yet

- **WHEN** `record status` runs on a record that has never been delivered
- **THEN** it reports the body's hashes, the item counts, that no delivery was made, and the agents
  reached

#### Scenario: A body changed outside the product

- **WHEN** the body's text no longer matches the text the items ledger generates
- **THEN** the report shows both hashes and a fault line naming the first changed line

#### Scenario: A record without an items ledger

- **WHEN** `record status` runs on a record whose items ledger does not exist
- **THEN** it reports a fault naming `symphron record import --record NAME` and lists no item count

#### Scenario: A record past its end date

- **WHEN** a record's end date has passed
- **THEN** it is reported expired, with the one command that extends it

#### Scenario: The report's times

- **WHEN** a record's ledgers were updated and its projection was delivered
- **THEN** the report states the update's time and the delivery's time as the local date, time and
  UTC offset, and the files keep them in UTC

#### Scenario: A stored time the hook did not stamp

- **WHEN** a status file or the delivery log holds a time that is not in the hook's stamp form
- **THEN** the report shows it as stored

#### Scenario: Destination counts

- **WHEN** the record's words ledger holds own typed messages with a destination, without one, and decided by a rule
- **THEN** the report states those three counts and does not count control answers, relayed or pending-origin words

### Requirement: An item in force states the fields its level requires

The item commands SHALL check that a projected result states every field its level requires, and
the fields each level requires SHALL be declared in the body conventions. A value starting with
`none` counts as present; an empty value counts as missing; an unprojected item is not checked.
`symphron record status` SHALL list every projected ledger item lacking a required field or whose
Plan names no file or does not name it, and say `body defects: none` when none is found.

#### Scenario: An item in force that lacks a required field

- **WHEN** an active task states no Carrier and no Plan, and an active constraint states no Held by
- **THEN** the report states the count and lists `T-1 (task) lacks Carrier`, `T-1 (task) lacks Plan`
  and `C-1 (constraint) lacks Held by`

#### Scenario: A required field written as none

- **WHEN** a required field's value begins with `none`
- **THEN** the field counts as present, its reason included

#### Scenario: An item whose state is not projected

- **WHEN** a task is done and lacks its required fields
- **THEN** it is not checked and no defect is reported for it

#### Scenario: A body with no defects

- **WHEN** every item in force states its required fields and each Plan names its item
- **THEN** the report states `body defects: none`

## REMOVED Requirements

### Requirement: Readings in the body are kept as versions

**Reason**: Reading text is written and versioned by the item commands and the import, not
inferred from the body on projection; the item ledger no longer holds reading text.

**Migration**: `symphron record import` stores each existing item's reading as a version, and
`item add --reading` and `item read` write later versions. The readings ledger keeps its format
and history.
