## MODIFIED Requirements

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
