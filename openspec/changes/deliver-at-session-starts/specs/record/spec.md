## MODIFIED Requirements

### Requirement: The projection lists the person's messages without a destination

The projection SHALL carry a section for own typed messages without a destination: those typed in the
session it is made for since destinations were enabled, the most recent up to the conventions' limit
with id, client, local time and excerpt, the command that sets one, and only the count of older,
over-limit and other sessions' messages with `destination list`. With none the section is absent. It
is shortened, then omitted, rather than shorten or cut an item.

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

## ADDED Requirements

### Requirement: The projection gives up decisions before open work

Over its budget the projection SHALL shorten and cut decisions first, then goals, then tasks, then
constraints, and within a level the older item before the newer. A question SHALL never be cut.

#### Scenario: Decisions and tasks over the budget

- **WHEN** a record of decisions and open tasks exceeds the budget by less than its decisions hold
- **THEN** every task is shown, and decisions are cut

#### Scenario: Two decisions of which one fits

- **WHEN** the budget leaves room for one of two decisions
- **THEN** the later one is shown
