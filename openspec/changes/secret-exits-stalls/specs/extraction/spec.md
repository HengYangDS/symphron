## MODIFIED Requirements

### Requirement: A reply given through Codex's question control is a control reply

The extraction SHALL return a message of the user's text that starts with the client's
question-control wrapper's opening tag and whose whole text is the wrapper as one control reply
per question answered, each with its asking tool, question and answer. A text that starts with
the opening tag and is no complete wrapper SHALL stop the run; a text holding the tag inside other
text SHALL be returned as the person's text. The turn's trigger is a clue only, not what makes a
message a reply.

#### Scenario: Two questions answered in one message

- **WHEN** a message of the user's text answers two questions through the question control
- **THEN** it is returned as two control replies, in the order the client wrote them, each with its question and its answer

#### Scenario: A typed message in the turn a reply came in

- **WHEN** a turn the question control started also carries a message the person typed
- **THEN** the typed message is returned as origin pending

#### Scenario: A reply with no completed item

- **WHEN** a question-control reply has no completed item in its turn
- **THEN** each reply carries the message's own record id and time

#### Scenario: Every answer blank

- **WHEN** every answer in the wrapper is blank
- **THEN** the message is not returned and is counted as left out

#### Scenario: The wrapper in another form

- **WHEN** a message's text starts with the wrapper's opening tag and lacks its closing tag, holds
  no JSON array after the tag, or holds an item that is not a call, a question and an answer
- **THEN** extraction stops with an error

#### Scenario: A message that mentions the wrapper tag

- **WHEN** a message's text holds the wrapper's opening tag or a complete wrapper inside other
  text, not at its start
- **THEN** it is returned as the person's text, not as a reply

### Requirement: A session record is read from where the previous read stopped

A read of a session record SHALL accept the place a previous read stopped and return only what is
new from there, together with the place this read stopped. For a log the place SHALL hold the byte
after the last whole line read, that line's length and hash, and the state the agent's extraction
carries across reads; a Codex completed item the place carries SHALL hold its identifier and time
only; for a store it SHALL hold the last row read of the session.

#### Scenario: A log that grew

- **WHEN** a read is given the place a previous read of the same log stopped at, and the log has lines after it
- **THEN** only those lines are read, and the messages they state are returned with the place after them

#### Scenario: A log rewritten since

- **WHEN** the log is shorter than the place, or the bytes at the place no longer hash the same
- **THEN** the log is read from its start, and a message already returned is not returned twice

#### Scenario: A line still being written

- **WHEN** the log ends in a line without its line feed
- **THEN** that line is left for a later read, and the place stops before it

#### Scenario: A store that grew

- **WHEN** a read is given the place of a previous read of a store, and the store holds rows after it
- **THEN** only those rows are read, and a message already returned is not returned again

#### Scenario: A store row changed in place

- **WHEN** a row before the place changed in place
- **THEN** it is not read again: the client changes only the flags that say which stored copy of a message stands, and a message's text does not change

#### Scenario: A Codex message completed after it was returned

- **WHEN** a completed item arrives for a message an earlier read already returned
- **THEN** no message is returned for it, the item waits in the place as its identifier and time
  without its text, and the read goes on, because a read that stopped would fail every later read
  of the same bytes

### Requirement: Words are kept verbatim with provenance

The extraction SHALL return each message with its text unchanged, a SHA-256 hash of that text, and the agent, session, message identifier and time it came from.

#### Scenario: A typed message preceded by a reminder block

- **WHEN** a person's message is stored after a reminder block the client added
- **THEN** the returned text is exactly what the person sent, without the reminder block

#### Scenario: Many reminder blocks before typed words

- **WHEN** a person's message holds many reminder blocks the client added, as blocks of their own
  or at the front of one text block, followed by the person's typed words
- **THEN** the extraction finishes in time that does not grow with the number of blocks; blocks
  holding only reminders are dropped, and a text block holding more than reminders keeps its text
