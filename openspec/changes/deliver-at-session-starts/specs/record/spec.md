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
