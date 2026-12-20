## ADDED Requirements

### Requirement: An unclassified host message is not recorded as the person's own words

The extraction SHALL leave out a Claude Code user-role record whose `origin.kind` is `unclassified`,
count it under `origin.kind=unclassified`, and never record it as the person's own words. An origin
kind the criteria do not name SHALL still stop the run.

#### Scenario: A host-injected message in a session record

- **WHEN** a user-role record states `origin.kind` = `unclassified` and a later record states
  `origin.kind` = `human`
- **THEN** the host-injected record is left out of the messages, counted under
  `origin.kind=unclassified`, and the run continues to return the later record

#### Scenario: An origin kind the criteria do not name

- **WHEN** a user-role record states an origin kind the criteria do not name
- **THEN** the run stops with `UnknownFormat` naming the kind
