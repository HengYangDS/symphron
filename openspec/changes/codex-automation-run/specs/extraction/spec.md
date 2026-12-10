## MODIFIED Requirements

### Requirement: The kind of a Codex user-role message decides whether it is a message

The extraction SHALL return a user-role message whose stated content kinds are exactly one kind the criteria list as the user's, SHALL leave out and count one whose kinds are all listed as injected, and SHALL stop on any other statement of kinds, on a message without an id of its own, on one that names no turn or another thread, and on one whose content is not a list of parts.

#### Scenario: The goal set for a thread

- **WHEN** a user-role message states the kind of a thread's goal
- **THEN** it is returned as origin pending, as stored, with that kind named in the evidence

#### Scenario: Content the client injected

- **WHEN** every kind a user-role message states is listed as injected
- **THEN** it is not returned and is counted as left out

#### Scenario: The prompt of a scheduled run

- **WHEN** a user-role message states only the kind of the prompt the client supplies when an automation starts a turn
- **THEN** it is not returned and is counted as left out, and the messages the person sent in the same session are read

#### Scenario: A kind the criteria do not know

- **WHEN** a user-role message states an unknown kind, a mix of the user's kind with another, or no kind
- **THEN** extraction stops with an error

#### Scenario: A message with no text

- **WHEN** a message of the user's kind holds no text, with or without a completed item that holds none either
- **THEN** it is not returned and is counted as left out

#### Scenario: A message that names another thread

- **WHEN** a user-role message, of the user's kind or injected, names a thread other than the log's
- **THEN** extraction stops with an error naming that message

#### Scenario: Content that is not text

- **WHEN** a message holds text and a part that is not text or not an object
- **THEN** the text is returned and the evidence says how many parts are not text
