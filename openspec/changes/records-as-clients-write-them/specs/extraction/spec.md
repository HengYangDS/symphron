## MODIFIED Requirements

### Requirement: No message is returned twice

The extraction SHALL identify a returned message by its session, its record id, its time and, for an answer of a form, its question, and SHALL stop when two returned messages would share that identity. The answers of one form SHALL be returned as one reply each, citing the one record that holds them; a blank answer SHALL be left out, and a reply whose every answer is blank SHALL be counted as left out.

#### Scenario: A form with two answers

- **WHEN** a Claude Code record answers two questions of a known form
- **THEN** two control replies are returned, each with its question, both citing that record, and nothing is counted as left out

#### Scenario: A form answer of text with its own spacing

- **WHEN** a Claude Code record answers a known form with text that begins or ends with spaces
- **THEN** the control reply holds that answer as typed

#### Scenario: A form answer that is not a string

- **WHEN** a Claude Code record answers a known form with `null`, an object, or a list that holds anything but text
- **THEN** extraction stops with an error naming the record and returns no message for it

#### Scenario: The same record twice

- **WHEN** a session file holds the same Claude Code record twice
- **THEN** the message is returned once

#### Scenario: One record with two texts

- **WHEN** a session file holds two Claude Code records of one id and time whose texts differ
- **THEN** extraction stops with an error naming the record

#### Scenario: One record id at two times

- **WHEN** two Claude Code records share an id and differ in time
- **THEN** both are returned

#### Scenario: An id shared with an injected Codex record

- **WHEN** a Codex user message carries the id of an earlier user-role record of any kind, copied or not
- **THEN** extraction stops with an error naming that id

### Requirement: Rows the Hermes client produced are left out

The extraction SHALL leave out, and count, every user-role row the client produced itself, and every row of a delegate child session that no chat took over.

#### Scenario: A compaction summary

- **WHEN** a user-role row is marked as a compaction summary
- **THEN** it is not returned and is counted as left out

#### Scenario: A generated display kind

- **WHEN** a user-role row carries a display kind the criteria list as generated
- **THEN** it is not returned and is counted as left out

#### Scenario: A message the model's safety filter refused

- **WHEN** a user-role row carries the display kind of a refused message
- **THEN** it is returned as origin pending like any other message

#### Scenario: A row the gateway only observed

- **WHEN** a user-role row is marked as observed and not as a prompt
- **THEN** it is not returned and is counted as left out

#### Scenario: A delegate child session

- **WHEN** a session is marked as delegated from another session
- **THEN** none of its messages is returned and each is counted as left out

#### Scenario: A delegate session that a chat took over

- **WHEN** a session marked as delegated is also marked as a chat's own
- **THEN** its messages are returned as origin pending

## ADDED Requirements

### Requirement: A record stated again is taken once

The Claude Code extraction SHALL return a message once when a record read before it in the same read has
its identity, its content and the fields its origin is told from, and SHALL count the repeat as left
out. A repeated record SHALL open no offer and no form, and SHALL answer none.

#### Scenario: A history written again

- **WHEN** the client writes a conversation's history into the session file again
- **THEN** each message is returned once and each repeat is counted as left out

#### Scenario: A repeat that begins at an answer

- **WHEN** a button's answer is stated again without the offer before it, or after a newer offer
- **THEN** it is counted as a repeat, and the newer offer stays open

#### Scenario: A message after a repeated history

- **WHEN** a history that ends in an offer and its answer is stated again, and the person then types a text
  that equals one of the options
- **THEN** the text is returned as the person's own words and as no answer to the offer

#### Scenario: A repeat after the place a read stopped at

- **WHEN** a record that an earlier read took is stated again in the lines a later read takes
- **THEN** nothing is stored twice, and the lines after it are read
