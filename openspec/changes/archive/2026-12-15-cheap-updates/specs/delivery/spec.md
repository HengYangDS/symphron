## MODIFIED Requirements

### Requirement: The Hermes hook updates the ledgers at the end of each turn

At the end of each turn the Hermes hook SHALL extract the session's words and question log from its store, reading the rows stored since the previous update, store what is new, and keep the time and outcome of the update, and the place it read to, beside the ledgers, stopping at the configured time limit and continuing at the next turn's end.

#### Scenario: A turn ends

- **WHEN** `post_llm_call` runs for a served session
- **THEN** the words and question log entries not stored yet are stored and the update's time and outcome are written beside the ledgers, and the hook prints nothing

#### Scenario: A second turn ends

- **WHEN** a turn ends after an update that read the store to its last row
- **THEN** only the rows stored since are read, and a message the earlier update returned is not returned again

#### Scenario: A row changed in place

- **WHEN** a row the earlier update read changed in place
- **THEN** it is not read again: the client changes only the flags that say which stored copy of a message stands, and a message's text does not change

#### Scenario: An update reaches its time limit

- **WHEN** storing has not finished at the configured time limit
- **THEN** the update stops there, records that it was stopped, and the next turn's end continues from what was stored

#### Scenario: The payload cannot be read

- **WHEN** standard input is not a JSON object or names no event
- **THEN** the hook prints nothing and exits successfully

### Requirement: The Codex hook updates the ledgers at the end of each turn

At the end of each turn the Codex hook SHALL extract the session's words from its transcript, reading
the lines written since the previous update, store what is new, and keep the time and outcome of the
update, and the place it read to, beside the ledgers, stopping at the configured time limit and
continuing at the next turn's end.

#### Scenario: A turn ends

- **WHEN** `Stop` runs for a served session and the payload names its transcript
- **THEN** the words not stored yet are stored and the update's time and outcome are written beside
  the ledgers, and the hook prints nothing

#### Scenario: A second turn ends

- **WHEN** a turn ends after an update that read the transcript to its last whole line
- **THEN** only the lines written since are read, and the messages they hold are stored

#### Scenario: A transcript rewritten since

- **WHEN** the transcript is shorter than the place the last update read to, or its bytes there are
  no longer the same
- **THEN** the transcript is read from its start and nothing already stored is stored twice

#### Scenario: A place that does not move

- **WHEN** an update reads lines and the store refuses or stops before storing them
- **THEN** the place stays where it was and the next turn's end reads those lines again

#### Scenario: An update reaches its time limit

- **WHEN** storing has not finished at the configured time limit
- **THEN** the update stops there, records that it was stopped, and the next turn's end continues
  from what was stored

#### Scenario: The payload cannot be read

- **WHEN** standard input is not a JSON object or names no event
- **THEN** the hook prints nothing and exits successfully
