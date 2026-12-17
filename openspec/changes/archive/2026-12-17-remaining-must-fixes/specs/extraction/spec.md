## MODIFIED Requirements

### Requirement: No message is returned twice

The extraction SHALL identify a returned message by its session, its record id, its time and, for an answer of a form, its question, and SHALL stop when two returned messages would share that identity. The answers of one form SHALL be returned as one reply each, citing the one record that holds them; an answer that is only whitespace SHALL be left out, and a reply whose every answer is blank SHALL be counted as left out. A form answer that is not a string SHALL stop the run.

#### Scenario: A form with two answers

- **WHEN** a Claude Code record answers two questions of a known form
- **THEN** two control replies are returned, each with its question, both citing that record, and nothing is counted as left out

#### Scenario: A form answer of text with its own spacing

- **WHEN** a Claude Code record answers a known form with text that begins or ends with spaces
- **THEN** the control reply holds that answer as typed

#### Scenario: A form answer that is not a string

- **WHEN** a Claude Code record answers a known form with `null`, a list or an object
- **THEN** extraction stops with an error naming the record and returns no message for it

#### Scenario: The same record twice

- **WHEN** a session file holds the same Claude Code record twice
- **THEN** extraction stops with an error naming the record

#### Scenario: One record id at two times

- **WHEN** two Claude Code records share an id and differ in time
- **THEN** both are returned

#### Scenario: An id shared with an injected Codex record

- **WHEN** a Codex user message carries the id of an earlier user-role record of any kind, copied or not
- **THEN** extraction stops with an error naming that id
