## Purpose

Reads a coding agent's session record and returns each message with the evidence of its
origin, so that a person's own words can be told apart from what an agent generated or
another session relayed.

## ADDED Requirements

### Requirement: A Hermes message is returned as origin pending with its session source

The extraction SHALL return each user message of a Hermes session store verbatim as origin pending, naming the source of its session as a clue, and SHALL never return one as the person's own words.

#### Scenario: A message of an interactive session

- **WHEN** a user message belongs to a session whose source the criteria list
- **THEN** it is returned as origin pending, with its text as stored for display and the session source in its evidence

#### Scenario: The copy sent to the model carries more text

- **WHEN** a user message has a model-side copy that differs from the text stored for display
- **THEN** the text stored for display is returned

#### Scenario: A message with structured content

- **WHEN** a user message is stored as structured parts
- **THEN** the text of its text parts is returned in order and the other parts are dropped

#### Scenario: A message archived by a compaction

- **WHEN** a user message is no longer in the live context because a compaction archived it
- **THEN** it is returned like any other message

#### Scenario: A message stored more than once

- **WHEN** several rows of one session share a message identifier
- **THEN** one message is returned for them, with the text of the latest copy that is live or archived

#### Scenario: A message the person took back

- **WHEN** no copy of a user message is live or archived by a compaction
- **THEN** it is returned once as origin pending and its evidence says it was taken back

### Requirement: Rows the Hermes client produced are left out

The extraction SHALL leave out, and count, every user-role row the client produced itself, and every row of a delegate child session.

#### Scenario: A compaction summary

- **WHEN** a user-role row is marked as a compaction summary
- **THEN** it is not returned and is counted as left out

#### Scenario: A generated display kind

- **WHEN** a user-role row carries a display kind the criteria list as generated
- **THEN** it is not returned and is counted as left out

#### Scenario: A row the gateway only observed

- **WHEN** a user-role row is marked as observed and not as a prompt
- **THEN** it is not returned and is counted as left out

#### Scenario: A delegate child session

- **WHEN** a session is marked as delegated from another session
- **THEN** none of its messages is returned and each is counted as left out

### Requirement: Unknown structure in a Hermes store stops the run

The extraction SHALL stop with an error when a session store states something the criteria do not know.

#### Scenario: A session source the criteria do not know

- **WHEN** a user message belongs to a session whose source is not in the criteria
- **THEN** extraction stops with an error naming that source

#### Scenario: A display kind the criteria do not know

- **WHEN** a user-role row carries a display kind that is not in the criteria
- **THEN** extraction stops with an error naming that kind

#### Scenario: A store without the expected columns

- **WHEN** the store lacks a column the extraction reads
- **THEN** extraction stops with an error naming the column
