## ADDED Requirements

### Requirement: A Claude Code turn the client started itself is never the person's own words

The extraction SHALL leave out a Claude Code user-role record whose `origin.kind` is
`auto-continuation`, count it under `origin.kind=auto-continuation`, and never record it as the
person's own words. An origin kind the criteria do not name SHALL still stop the run.

#### Scenario: A record the client writes for a turn it started itself

- **WHEN** a user-role record states `origin.kind` = `auto-continuation`, with the prompt source
  `system`, the turn origin `auto_continuation` and the record marked as generated
- **THEN** its text is left out of the messages, counted under `origin.kind=auto-continuation`,
  and the run continues

#### Scenario: A kind the criteria do not name

- **WHEN** a user-role record states an origin kind the criteria do not name
- **THEN** extraction stops with `UnknownFormat` naming the kind
