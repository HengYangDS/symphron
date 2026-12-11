## MODIFIED Requirements

### Requirement: A control reply is recorded with its question

The extraction SHALL return a reply given through a question control together with the question it answers. Buttons whose call was refused before it ran were never shown, so they answer nothing.

#### Scenario: An answered question form

- **WHEN** a question form was answered
- **THEN** each answer is returned as a control reply with its question

#### Scenario: A reply equal to an offered button

- **WHEN** a person's message equals a label of the buttons offered just before it, with no other user-role record between the offer and the message apart from a tool's result
- **THEN** it is returned as a control reply with the question those buttons asked

#### Scenario: A reply equal to a button offered earlier

- **WHEN** a person's message equals a label of offered buttons, and a form the agent asked later, a form's answer, a relayed message, a generated record or a message of unstated origin lies between the offer and the message
- **THEN** it is returned as the person's own words, with no question attached

#### Scenario: Buttons refused before they were shown

- **WHEN** the call that offered buttons has a result that is an error the criteria mark as a refusal before the call ran, and a person's message equals one of their labels
- **THEN** the message is returned as the person's own words, with no question attached, and options of a shape the criteria do not know do not stop the extraction

#### Scenario: Buttons whose options cannot be read

- **WHEN** a call offers options that are not objects, its result marks no refusal, and a person's message follows
- **THEN** the extraction stops with an error naming the control
