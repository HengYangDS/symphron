## MODIFIED Requirements

### Requirement: A control reply is recorded with its question

The extraction SHALL return a reply given through a question control together with the question it answers. Buttons whose call was refused before it ran were never shown, so they answer nothing.

#### Scenario: An answered question form

- **WHEN** a question form was answered
- **THEN** each answer is returned as a control reply with its question

#### Scenario: A reply equal to an offered button

- **WHEN** a person's message equals a label of the buttons offered just before it, with no other user-role record sent between the offer and the message apart from a tool's result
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

## ADDED Requirements

### Requirement: An offer is answered once

An offer of buttons SHALL open the first time the session's record holds it. Held again, it SHALL be
answered only by the message that closed it the first time, in the same read or a later one, and by none
when it was withdrawn or refused before it was shown. A record older than the open offer SHALL neither
answer nor close it.

#### Scenario: A refused approval

- **WHEN** the person answered "No", the record then holds the history again up to the offer, wholly or in
  parts read one after the other, and the person types "Yes"
- **THEN** "Yes" is returned as the person's own words, with no question attached

#### Scenario: A whole history written again

- **WHEN** a later read holds the whole history again, and the offer at its end still waits
- **THEN** each repeated answer is returned with its own question as before, and the next message answers the
  offer that waits

#### Scenario: A message sent before the offer was made

- **WHEN** a message sent while the agent worked stands in the record after an offer made later
- **THEN** it answers nothing, and the message that follows can still answer the offer

#### Scenario: An offer that was withdrawn or never shown

- **WHEN** the record holds such an offer again
- **THEN** no message answers it
