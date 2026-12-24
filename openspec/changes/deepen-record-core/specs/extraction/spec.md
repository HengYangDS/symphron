## MODIFIED Requirements

### Requirement: A Codex user message is read from two records that agree

The extraction SHALL take a user message from the message the client handed to the model, giving
it that record's id and time whether or not a completed item reports it. A completed item of its
turn with the same text SHALL match a message marked as the user's text; one that matches none,
names another thread or none, sits in another envelope, is copied or repeats an id SHALL stop the
run, except that a continued read keeps an unmatched item for a later message.

#### Scenario: A message with no completed item

- **WHEN** a message marked as the user's text has no completed item in its turn
- **THEN** it is returned as origin pending, and its evidence says no completed item was recorded

#### Scenario: The id and time of a message a completed item reports

- **WHEN** a message marked as the user's text has a completed item of its turn with the same text
- **THEN** the returned message carries its own message record's id and time, and the completed
  item confirms its text

#### Scenario: The id and time of a message no completed item reports

- **WHEN** a message marked as the user's text has no completed item
- **THEN** the returned message carries its own record's id and time

#### Scenario: A turn cut short after its first message

- **WHEN** a turn holds two messages and a completed item for the first only
- **THEN** both are returned, and the evidence of the second says no completed item was recorded

#### Scenario: Texts that differ

- **WHEN** a completed user message carries a text other than the one handed to the model
- **THEN** extraction stops with an error naming the completed message

#### Scenario: A completed message of another thread

- **WHEN** a completed user message names a thread other than the log's, or names none
- **THEN** extraction stops with an error naming the completed message

#### Scenario: Two messages that would share an id

- **WHEN** a message with no completed item and a completed message of another turn carry the same id
- **THEN** extraction stops with an error naming that id

#### Scenario: A turn whose messages and completed items are not in the same order

- **WHEN** a turn's messages and its completed items hold the same texts in a different order
- **THEN** each message is paired with the completed item of the same text

#### Scenario: A completed item that arrives before its message in a continued read

- **WHEN** a continued read holds a completed user message whose turn has no message waiting for it
- **THEN** the item waits in the place without its text, and a later read holding the message
  returns it with the message record's id and time, the item confirming its text

#### Scenario: A carried item that matches no waiting message

- **WHEN** a completed item arrives in a continued read while a message of its turn waits for its own item, and the item's text differs from that message's
- **THEN** extraction stops with an error naming the completed item
