## ADDED Requirements

### Requirement: A destination is recorded for each of the person's typed messages

The record SHALL keep a destinations ledger whose entries name a message by its id and text
hash and give its destination: an item id of the body, or none with a reason code from the
conventions' list. Only own typed messages (source `own`, no control answer) need one. The latest
entry for a message SHALL be in force and earlier entries SHALL stay. An entry names its writer (a
rule with version, or an agent with client and session) and its UTC time.

#### Scenario: A message merged into an item

- **WHEN** an agent records a destination pointing the message at an item id the body holds
- **THEN** the ledger holds one entry for the message with that item, the agent, its session and the UTC time

#### Scenario: A message that is not a request

- **WHEN** an agent records a destination of none with a reason code the conventions list
- **THEN** the ledger holds one entry for the message with that reason and no item

#### Scenario: A later destination for one message

- **WHEN** a message has an entry and another entry is recorded for it
- **THEN** the later entry is in force and the earlier entry stays in the ledger

#### Scenario: Messages that need no destination

- **WHEN** the ledger holds a control answer, a relayed message and a pending-origin message
- **THEN** none of them is listed as without a destination and none is counted

#### Scenario: A message that is in no words ledger

- **WHEN** a destination names a message id and hash the words ledger does not hold
- **THEN** it is refused naming the message and no line is written

#### Scenario: An item the body does not hold

- **WHEN** a destination names an item id the body does not hold
- **THEN** it is refused naming the item and no line is written

#### Scenario: A reason code outside the conventions

- **WHEN** a destination of none names a reason code not in the conventions' list
- **THEN** it is refused naming the code and no line is written

### Requirement: The acknowledgement rule writes destinations at the end of a turn

After a turn's words are stored, the hook SHALL apply the acknowledgement rule to each own typed
message without a destination: when the text with whitespace removed, case-folded, is in the
conventions' word list within its length limit, the hook SHALL append a destination of none with
reason `acknowledgement`, naming the rule and its version. Other texts SHALL stay undestined, and a
destined message SHALL not get another entry.

#### Scenario: A listed acknowledgement

- **WHEN** the person typed a text in the acknowledgement list, such as ` 继续 ` or `OK`, and it has no destination
- **THEN** the rule writes one entry of none with reason `acknowledgement`, naming the rule and the version the conventions state

#### Scenario: A text outside the list

- **WHEN** the person typed a text whose whitespace-stripped, case-folded form is not in the list, or is longer than the limit
- **THEN** the rule writes nothing for it

#### Scenario: A message already destined

- **WHEN** a message in the list already has a destination
- **THEN** the rule writes nothing for it

#### Scenario: The rule version changes

- **WHEN** the conventions change the list or the rule version
- **THEN** later rule entries carry the new version and earlier entries keep the version they were written with

### Requirement: The projection lists the person's messages without a destination

The projection SHALL carry a section for own typed messages without a destination stored after
destinations were enabled, listing the most recent up to the conventions' limit with id, client,
local time and excerpt, and the command that sets one; older or over-limit messages are named by
count with `destination list`. The section is absent when nothing is to show and is shortened, then
omitted, rather than shorten or cut an item.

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

### Requirement: The destination command records and lists destinations

`symphron destination set --record NAME --message ID (--item ITEM | --none REASON) --agent AGENT
--session ID` SHALL append a destination for the own typed message under that id, refusing without
writing for an unknown record, an unknown or ambiguous message, an item outside the body or a
reason outside the conventions. `symphron destination list [--record NAME] [--limit N]` SHALL
apply the rule and print remaining undestined messages oldest first, at most N, with id, client,
time and text.

#### Scenario: An agent sets a destination

- **WHEN** `destination set` names a stored own typed message, an item of the body, an agent and a session
- **THEN** one entry is appended and the command exits 0

#### Scenario: A refusal writes nothing

- **WHEN** `destination set` is refused for an unknown record, an unknown or ambiguous message, an item outside the body or a reason outside the conventions
- **THEN** the command exits non-zero with a message naming the offending thing and the destinations ledger is unchanged

#### Scenario: Listing after the rule

- **WHEN** `destination list` runs on a record whose undestined messages include a listed acknowledgement
- **THEN** the rule's entry is written and the message is not listed, and the remaining messages are listed oldest first

#### Scenario: The list limit

- **WHEN** `destination list --limit N` runs and more than N messages remain undestined
- **THEN** at most N messages are printed

#### Scenario: Nothing left to list

- **WHEN** every own typed message has a destination
- **THEN** the command prints that none is without a destination and exits 0

## MODIFIED Requirements

### Requirement: A record's state is reported

`symphron record status` SHALL report, for each record, the body's path and declared and current
hashes, item counts by state, the last update's time and outcome, the last delivery's time and
size, the agents reached, and the counts of own typed messages with a destination, without one, and
decided by a rule. Two times SHALL be in host local time with UTC offset; status files and the
delivery log keep UTC.

#### Scenario: A record nothing has served yet

- **WHEN** `record status` runs on a record that has never been delivered
- **THEN** it reports the body's hashes, the item counts, that no delivery was made, and the agents
  reached

#### Scenario: A body changed outside the product

- **WHEN** the body's text no longer hashes to the hash the declaration recorded
- **THEN** the report shows both hashes, so the change is visible without the product having made it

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
