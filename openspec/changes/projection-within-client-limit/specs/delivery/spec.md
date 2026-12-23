## ADDED Requirements

### Requirement: A delivery fits what the client puts in front of the model

Where a client's criteria state a limit on the text a hook adds, the hook SHALL fit the projection
into what that limit leaves after the lines the hook writes around it, and SHALL use the record's
budget when that is smaller. The header and the delivery log SHALL count what was shortened and cut to
fit. When the items that are never cut exceed the limit by themselves, the projection SHALL say that
it is over budget.

#### Scenario: A budget larger than the client's limit

- **WHEN** a record declares a budget larger than the Claude Code limit, its full projection exceeds
  that limit, and a prompt arrives
- **THEN** the added text is within the limit and its header counts the items shortened or cut

#### Scenario: After compaction

- **WHEN** the same record is delivered after the session was compacted
- **THEN** the added text, with its line about the compaction, is within the limit

#### Scenario: A budget smaller than the client's limit

- **WHEN** a record declares a budget smaller than the client's limit
- **THEN** the projection keeps within the declared budget
