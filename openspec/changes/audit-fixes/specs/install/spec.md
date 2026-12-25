## MODIFIED Requirements

### Requirement: The install writes only what it owns

An apply SHALL add only entries whose command is exactly `symphron hook <agent>` and only the text
between Symphron's markers, preserve every other tool's entries and values, and write nothing into
a file it cannot read as its format or whose reply-form markers do not pair, naming that file
instead. A hook event whose value is not a list of matcher groups SHALL be reported as a fault of
its file, not raised as an unexpected error.

#### Scenario: A free location

- **WHEN** the agent's configuration holds no Symphron entry for an event
- **THEN** the apply adds one entry and preserves every other entry and value

#### Scenario: Other tools hold entries

- **WHEN** the event already holds entries of other tools
- **THEN** the apply adds Symphron's entry beside them and their entries and values stay as they
  were

#### Scenario: The configuration cannot be read

- **WHEN** a configuration file is not valid JSON or a reply-form block's markers do not pair
- **THEN** nothing in that file changes, the file is named in the report, and the other files of
  the run are still written

#### Scenario: A hook event that is not a list

- **WHEN** a configuration file is valid JSON and a hook event holds `null` or another value that
  is not a list of matcher groups
- **THEN** the plan refuses the file, the check reports its entries unreadable, the apply writes
  nothing into it and reports it refused, and none of them raises an unexpected error

## ADDED Requirements

### Requirement: An event holds Symphron's entry as declared

An event SHALL be reported as holding its entry only when it holds exactly one entry whose command
is `symphron hook <agent>` and that entry is the declared one. Any other number of entries with that
command SHALL be reported as stale, and an apply SHALL leave exactly one of them, the declared one,
with every other tool's entry unchanged.

#### Scenario: A second Symphron entry at an event

- **WHEN** an event holds the declared Symphron entry and a second entry whose command is
  `symphron hook <agent>`, under another matcher or with another timeout
- **THEN** the plan and the check report that event as stale, and the apply leaves exactly one
  Symphron entry there, the declared one, with every other tool's entries unchanged
