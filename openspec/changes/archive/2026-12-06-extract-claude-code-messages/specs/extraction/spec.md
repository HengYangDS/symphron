## Purpose

Reads a coding agent's session record and returns each message with the evidence of its
origin, so that a person's own words can be told apart from what an agent generated or
another session relayed.

## ADDED Requirements

### Requirement: Messages are sorted by evidence of origin

The extraction SHALL sort each text message of a session record by the origin the record itself states, and SHALL record a message as the person's own words only when the record states that a person sent it.

#### Scenario: A message the record attributes to a person

- **WHEN** a text record states that a person sent it
- **THEN** it is returned as the person's own words, with the evidence used

#### Scenario: A message relayed from another session

- **WHEN** a text record states that another session sent it
- **THEN** it is returned as relayed, with the sender named, and not as the person's own words

#### Scenario: A generated record

- **WHEN** a text record is a background notification, a scheduled or automatic prompt, a summary, a command or command output
- **THEN** it is not returned as a message and is counted as left out

#### Scenario: A message sent while the agent was working

- **WHEN** a message reached the session while the agent was working, and the record stores it apart from ordinary messages
- **THEN** it is returned in the class its stated origin gives it, the same as an ordinary message

#### Scenario: A message with no evidence of origin

- **WHEN** a text record carries nothing that states who sent it or that it was generated
- **THEN** it is returned as origin pending, and not as the person's own words

### Requirement: Words are kept verbatim with provenance

The extraction SHALL return each message with its text unchanged, a SHA-256 hash of that text, and the agent, session, message identifier and time it came from.

#### Scenario: A typed message preceded by a reminder block

- **WHEN** a person's message is stored after a reminder block the client added
- **THEN** the returned text is exactly what the person sent, without the reminder block

### Requirement: A control reply is recorded with its question

The extraction SHALL return a reply given through a question control together with the question it answers.

#### Scenario: An answered question form

- **WHEN** a question form was answered
- **THEN** each answer is returned as a control reply with its question

#### Scenario: A reply equal to an offered button

- **WHEN** a person's message equals a label of the buttons offered just before it, with no other user-role record between the offer and the message apart from a tool's result
- **THEN** it is returned as a control reply with the question those buttons asked

#### Scenario: A reply equal to a button offered earlier

- **WHEN** a person's message equals a label of offered buttons, and a form the agent asked later, a form's answer, a relayed message, a generated record or a message of unstated origin lies between the offer and the message
- **THEN** it is returned as the person's own words, with no question attached

### Requirement: Unknown structure stops the run

The extraction SHALL stop with an error that names the unknown value when a record states an origin the criteria do not know, and SHALL report how many messages it returned in each class and how many lines it could not read.

#### Scenario: An origin the criteria do not know

- **WHEN** a record states an origin that is not in the criteria
- **THEN** extraction stops with an error naming that origin and returns no messages

#### Scenario: A line that cannot be read

- **WHEN** one line of the record is not valid JSON
- **THEN** the other messages are returned and the report counts one unreadable line

### Requirement: Two statements of origin must agree

The extraction SHALL compare the prompt source a record states with the origin it states. A message whose origin is a person and whose prompt source marks generated content SHALL be returned as origin pending and counted as a contradiction. A person's origin beside a prompt source the criteria do not list SHALL stop the run.

#### Scenario: A person's origin beside an agreeing prompt source

- **WHEN** a record states a person as its origin and a prompt source the criteria list as agreeing with a person's input
- **THEN** the message is returned as the person's own words with the origin as its evidence

#### Scenario: A person's origin beside a generated prompt source

- **WHEN** a record states a person as its origin and a prompt source the criteria list as generated
- **THEN** the message is returned as origin pending, its evidence names both statements, and one contradiction is counted

#### Scenario: A person's origin beside an unknown prompt source

- **WHEN** a record states a person as its origin and a prompt source that is not in the criteria
- **THEN** extraction stops with an error naming that prompt source

### Requirement: A client version outside the checked list is counted

The extraction SHALL read the client version from each record that carries it and count one `unchecked_version` for each record whose version is not in the criteria's `checked_versions`. A version not in the list does not stop the run.

#### Scenario: A session record from a checked client version

- **WHEN** a system record carries a client version that is in the criteria's `checked_versions`
- **THEN** no unchecked version is counted and extraction continues

#### Scenario: A session record from an unchecked client version

- **WHEN** a system record carries a client version that is not in the criteria's `checked_versions`
- **THEN** one `unchecked_version` is counted and extraction continues with the remaining records
