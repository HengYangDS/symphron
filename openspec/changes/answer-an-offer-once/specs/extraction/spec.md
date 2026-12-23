## MODIFIED Requirements

### Requirement: A control reply is recorded with its question

The extraction SHALL return a reply given through a question control together with the question it answers. Buttons whose call was refused before it ran were never shown, so they answer nothing. A message that is not shown to have been sent after the buttons were offered answers nothing.

#### Scenario: An answered question form

- **WHEN** a question form was answered
- **THEN** each answer is returned as a control reply with its question

#### Scenario: A reply equal to an offered button

- **WHEN** a person's message equals a label of the buttons offered just before it, with no other user-role record between the offer and the message apart from a tool's result
- **THEN** it is returned as a control reply with the question those buttons asked

#### Scenario: A reply equal to a button offered earlier

- **WHEN** a person's message equals a label of offered buttons, and a form the agent asked later, a form's answer, a relayed message, a generated record or a message of unstated origin lies between the offer and the message
- **THEN** it is returned as the person's own words, with no question attached

#### Scenario: A message sent before the buttons were offered

- **WHEN** a message sent while the agent worked stands in the record after buttons that the agent offered meanwhile, and equals one of their labels
- **THEN** it is returned as the person's own words, with no question attached, and what follows it does not answer those buttons either

#### Scenario: Buttons refused before they were shown

- **WHEN** the call that offered buttons has a result that is an error the criteria mark as a refusal before the call ran, and a person's message equals one of their labels
- **THEN** the message is returned as the person's own words, with no question attached, and options of a shape the criteria do not know do not stop the extraction

#### Scenario: Buttons whose options cannot be read

- **WHEN** a call offers options that are not objects, its result marks no refusal, and a person's message follows
- **THEN** the extraction stops with an error naming the control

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

- **WHEN** a session file holds the same Claude Code record twice, with one id, one time and one content
- **THEN** its message is returned once, and the second record is counted as left out

#### Scenario: One record id and time with two contents

- **WHEN** two user-role Claude Code records share an id and a time and differ in content
- **THEN** extraction stops with an error naming the record

#### Scenario: One record id at two times

- **WHEN** two Claude Code records share an id and differ in time
- **THEN** both are returned

#### Scenario: An id shared with an injected Codex record

- **WHEN** a Codex user message carries the id of an earlier user-role record of any kind, copied or not
- **THEN** extraction stops with an error naming that id

## ADDED Requirements

### Requirement: What a client writes again is judged once

A client may write a part of a session's history into its record again. The extraction SHALL judge each
question and each user-role record of a Claude Code session the first time alone, in one read and across
reads. The words it returns and the questions it logs SHALL be those of the same history written once.

#### Scenario: A refused approval

- **WHEN** the person answered "No", the record then holds the history again up to the question, and the person types "Yes"
- **THEN** "Yes" is returned as the person's own words, with no question attached

#### Scenario: A question refused before it was shown

- **WHEN** the record holds such a question again without its refusal
- **THEN** the question is not logged as shown

#### Scenario: A question that still waits

- **WHEN** the record holds a part of the history again while a question with buttons waits for its answer
- **THEN** the person's next message can still answer it

#### Scenario: A question that was withdrawn or never shown

- **WHEN** the record holds such a question again
- **THEN** no message answers it

#### Scenario: A session read before by an earlier version

- **WHEN** an update continues a session whose cursor does not say what was judged
- **THEN** what lies before the cursor is read once more, over several updates where one is too short, nothing of it is returned again, and the reading goes on from there; a record cut or replaced meanwhile is read from its start as a new one
