## MODIFIED Requirements

### Requirement: The projection separates basis from what is to be confirmed

The projection SHALL show each item on one line under its level: the person's words between `「` and
`」`, then `→` and the agent's reading. Words not found among the stored messages SHALL be marked
`unverified`, and a reading in any state but the usual one, not restated, SHALL name its state. The
header SHALL say what may be acted on: the person's words and confirmed readings, and the rest only in
ways that can be undone.

#### Scenario: A confirmed reading

- **WHEN** an item's latest reading version is confirmed
- **THEN** the reading is shown marked confirmed

#### Scenario: A reading not yet confirmed

- **WHEN** an item's latest reading version waits for an answer or is not contradicted
- **THEN** the reading is shown with that state, and one never restated is shown without a state

#### Scenario: An unverified quote

- **WHEN** an item's quote is not verified
- **THEN** it is shown marked `unverified`, apart from the item's verified words

#### Scenario: A corrected reading

- **WHEN** an item's latest reading version is corrected or void
- **THEN** only the item's words are shown

#### Scenario: A quote inside a gloss

- **WHEN** a note stands after an item's words
- **THEN** the projection does not show the note, and the body keeps it

#### Scenario: A reading cut to its first sentence

- **WHEN** a reading has more than one sentence or is longer than its limit
- **THEN** its beginning is shown, ending in `…`

#### Scenario: The header names its source

- **WHEN** a projection is made
- **THEN** its header names the record, and the command that prints one item in full when anything was given up

### Requirement: The projection keeps within its budget without losing what must not be cut

The projection SHALL keep within its character budget, SHALL never cut an item of a never-cut class,
and SHALL say in its header how many items are shown without their reading and how many are left out.
The reading of an item whose words are shorter than the conventions' `telling_words` SHALL not be given
up.

#### Scenario: Within budget

- **WHEN** the full projection fits the budget
- **THEN** nothing is given up, and the header counts nothing as given up

#### Scenario: Over budget

- **WHEN** the full projection is over the budget
- **THEN** readings of items whose words tell are given up before any item is left out, both from the lowest class first, and the header gives both counts

#### Scenario: An item with no words

- **WHEN** an item has no quoted words
- **THEN** its reading is never shortened away, and if it has no reading either, a line says that no words were recorded

#### Scenario: Never-cut classes over budget

- **WHEN** the items of the never-cut classes alone exceed the budget
- **THEN** all of them are kept, shortened to their quotes, and the header says the budget was exceeded

#### Scenario: Words that do not tell

- **WHEN** an item's words are "go on" and the budget has room for its line
- **THEN** its reading is shown, though readings of items with telling words were given up

### Requirement: The projection lists the person's messages without a destination

The projection SHALL be followed, where the budget leaves room, by a section for own typed messages
without a destination: those of the session it is made for since destinations were enabled, the most
recent up to the conventions' limit with id, local time and excerpt; the command that sets one, with
the agent and session filled in; and the count of all others with `destination list`. With none the
section is absent.

#### Scenario: A new message without a destination

- **WHEN** a prompt brings a projection and the person's message stored after the record's mark has no destination
- **THEN** the section lists it with its id, client, local time and excerpt, and names the `destination set` command

#### Scenario: Messages the rule or an agent destined

- **WHEN** a new message has a destination entry
- **THEN** the section does not list it

#### Scenario: More new messages than the limit

- **WHEN** more new messages are without a destination than the limit
- **THEN** the section lists the most recent up to the limit and names the count of the earlier ones with the `destination list` command

#### Scenario: Messages that predate the mark

- **WHEN** the words ledger holds own typed messages without a destination that were stored before the record's mark
- **THEN** the section names their count and the `destination list` command and does not list them

#### Scenario: Nothing without a destination

- **WHEN** every own typed message has a destination and none is older
- **THEN** the projection has no such section

#### Scenario: The budget leaves no room

- **WHEN** the body's projection fills the budget
- **THEN** the items are shortened and cut by the body's own rules and the section is shortened or omitted instead of displacing an item

#### Scenario: Messages typed in other sessions

- **WHEN** messages typed in two other sessions have no destination
- **THEN** the section states their count and the `destination list` command, and shows no part of them

### Requirement: The projection reads items from the ledger

The projection SHALL build its items from the items ledger and each item's latest reading
version, and SHALL NOT read or write the body file. The same marks, budget and order of giving up SHALL apply.

#### Scenario: The body deleted

- **WHEN** the projection runs on a record whose items ledger and readings ledger are readable and
  whose body file is missing
- **THEN** the projection is made from the ledger and the record is delivered

#### Scenario: An item changed by a command

- **WHEN** an item's state, level or words change by an item command and the projection runs
- **THEN** the projection reflects the ledger's latest version

## ADDED Requirements

### Requirement: The projection says only what an agent can use

The projection SHALL not show notes on when or where words were said, nor a relation to an item that it
does not show. A limiting item that is shown SHALL be named on the line of the item it limits.

#### Scenario: A limit that is not shown

- **WHEN** an item is limited by one item that the projection shows and one that it does not
- **THEN** its line names the first and not the second

### Requirement: One item can be printed whole

`symphron item show --record NAME --id ID` SHALL print the item as the generated body writes it, and
SHALL refuse an id that the record does not hold.

#### Scenario: An item in the record

- **WHEN** `item show` names an item of the record
- **THEN** it prints the item's heading and every field, uncut, and with `--json` the same text

#### Scenario: An unknown item

- **WHEN** `item show` names an id that the record does not hold
- **THEN** it refuses and names the id
