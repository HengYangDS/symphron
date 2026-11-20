## ADDED Requirements

### Requirement: No Codex message is recorded as the person's own words

The extraction SHALL return every user message of a Codex session log as origin pending, because no record of the log shows who sent a message. Its evidence SHALL name the trigger the client declared for its turn and the source of its thread, and SHALL say when the message is not the first of its turn.

#### Scenario: A turn the input box started

- **WHEN** a message belongs to a turn whose declared trigger is the input box
- **THEN** it is returned as origin pending, with that trigger and the thread source named

#### Scenario: A scripted run

- **WHEN** a message belongs to a thread started by a scripted run
- **THEN** it is returned as origin pending, with the trigger and the thread source named

#### Scenario: No trigger

- **WHEN** a message belongs to a turn that states no trigger
- **THEN** it is returned as origin pending, and the evidence says no trigger was stated

#### Scenario: A later message of a turn

- **WHEN** a turn holds more than one message
- **THEN** the evidence of each message after the first says it is not the first of its turn

#### Scenario: A turn that starts twice

- **WHEN** two start records of one turn declare different triggers
- **THEN** extraction stops with an error naming that turn

### Requirement: A Codex thread is identified by the first header of its log

The extraction SHALL take the thread and its source from the first session header of a log, SHALL leave out whole a thread whose source the criteria list as left out, and SHALL stop on a source the criteria do not know.

#### Scenario: A sub-agent thread

- **WHEN** the first header of a session log states a sub-agent's source
- **THEN** none of its messages is returned and each is counted as left out

#### Scenario: A header copied into a sub-agent's log

- **WHEN** a sub-agent's log holds a second header, copied from the thread it was forked from
- **THEN** the log is still read as the sub-agent's and none of its messages is returned

#### Scenario: A second header in another log

- **WHEN** a log that is not left out holds a second session header
- **THEN** extraction stops with an error

#### Scenario: A thread source the criteria do not know

- **WHEN** a session log states a plain or tagged thread source that is not in the criteria
- **THEN** extraction stops with an error naming that source

#### Scenario: No header

- **WHEN** a session log holds user messages and no session header
- **THEN** extraction stops with an error

### Requirement: A record copied from another thread is not a message of this thread

The extraction SHALL leave out, and count, a user message whose record is marked as copied from the thread this one was forked from.

#### Scenario: A copied message

- **WHEN** a user message's record carries the mark of a copied record
- **THEN** it is not returned and is counted as left out

### Requirement: A Codex user message is read from two records that agree

The extraction SHALL take a user message from the message the client handed to the model and marked as the user's text. When the turn also reports completed user messages, their number and their text SHALL equal those marked as the user's text; a difference SHALL stop the run.

#### Scenario: A message with no completed item

- **WHEN** a message marked as the user's text has no completed item in its turn
- **THEN** it is returned as origin pending, and its evidence says no completed item was recorded

#### Scenario: Content the client injected

- **WHEN** a user-role message is marked with a kind other than the user's text
- **THEN** it is not returned

#### Scenario: A completed message never marked as the user's text

- **WHEN** a turn reports a completed user message and marks no message of that turn as the user's text
- **THEN** extraction stops with an error naming the completed message

#### Scenario: Texts that differ

- **WHEN** a completed user message carries a text other than the one handed to the model
- **THEN** extraction stops with an error naming the completed message
