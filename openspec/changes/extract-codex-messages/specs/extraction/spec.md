## ADDED Requirements

### Requirement: A Codex message is sorted by the declared trigger of its turn

The extraction SHALL record a message of a Codex session log as the person's own words only when its thread is interactive and the client declared that the input box started its turn, and SHALL return every other message of a thread that is not a sub-agent's as origin pending with the declared trigger as a clue.

#### Scenario: A turn the input box started

- **WHEN** a message belongs to a turn of an interactive thread whose declared trigger is the input box
- **THEN** it is returned as the person's own words, and the evidence says the trigger was declared by the client

#### Scenario: A turn a queued message started

- **WHEN** a message belongs to a turn whose declared trigger is a queued message
- **THEN** it is returned as origin pending with that trigger named

#### Scenario: A scripted run

- **WHEN** a message belongs to a thread started by a scripted run
- **THEN** it is returned as origin pending with the trigger and the thread source named

#### Scenario: No trigger or an unlisted one

- **WHEN** a message belongs to a turn that states no trigger, or one the criteria do not list
- **THEN** it is returned as origin pending

#### Scenario: A sub-agent thread

- **WHEN** a session log belongs to a sub-agent
- **THEN** none of its messages is returned and each is counted as left out

#### Scenario: A thread source the criteria do not know

- **WHEN** a session log states a thread source that is not in the criteria
- **THEN** extraction stops with an error naming that source

### Requirement: A Codex user message is read from two records that agree

The extraction SHALL take a user message from the message the client handed to the model and marked as the user's text. When the turn also reports completed user messages, their number and their text SHALL equal those marked as the user's text; a difference SHALL stop the run.

#### Scenario: A message with no completed item

- **WHEN** a message marked as the user's text has no completed item in its turn
- **THEN** it is returned, sorted by the trigger of its turn, and its evidence says no completed item was recorded

#### Scenario: Content the client injected

- **WHEN** a user-role message is marked with a kind other than the user's text
- **THEN** it is not returned

#### Scenario: A completed message never marked as the user's text

- **WHEN** a turn reports a completed user message and marks no message of that turn as the user's text
- **THEN** extraction stops with an error naming the completed message

#### Scenario: Texts that differ

- **WHEN** a completed user message carries a text other than the one handed to the model
- **THEN** extraction stops with an error naming the completed message
