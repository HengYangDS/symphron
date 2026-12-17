## MODIFIED Requirements

### Requirement: A Codex user message is read from two records that agree

The extraction SHALL take a user message from the message the client handed to the model. A completed user message of a turn SHALL match a message of that turn marked as the user's text with the same text; one that matches none, does not name the log's thread, sits in another envelope, is marked as copied or repeats an id SHALL stop the run, except that a continued read keeps an unmatched completed item in the place for a later message.

#### Scenario: A message with no completed item

- **WHEN** a message marked as the user's text has no completed item in its turn
- **THEN** it is returned as origin pending, and its evidence says no completed item was recorded

#### Scenario: The id and time of a message a completed item reports

- **WHEN** a message marked as the user's text has a completed item of its turn with the same text
- **THEN** the returned message carries that completed item's id and time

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
- **THEN** the item waits in the place without its text, and a later read holding the message returns it with the item's id and time

#### Scenario: A carried item that matches no waiting message

- **WHEN** a completed item arrives in a continued read while a message of its turn waits for its own item, and the item's text differs from that message's
- **THEN** extraction stops with an error naming the completed item

### Requirement: A client version outside the checked list is counted

The extraction SHALL read the client version from each record that carries it and count one
`unchecked_version` for each record whose version is not in the criteria's `checked_versions`. A
version not in the list does not stop the run.

#### Scenario: A session record from a checked client version

- **WHEN** a system record carries a client version that is in the criteria's `checked_versions`
- **THEN** no unchecked version is counted and extraction continues

#### Scenario: A session record from an unchecked client version

- **WHEN** a system record carries a client version that is not in the criteria's
  `checked_versions`
- **THEN** one `unchecked_version` is counted and extraction continues with the remaining records

#### Scenario: A Codex session header from an unchecked client version

- **WHEN** a Codex session header carries a client version that is not in the criteria's
  `checked_versions`
- **THEN** one `unchecked_version` is counted and extraction continues

### Requirement: A session record is read from where the previous read stopped

A read of a session record SHALL accept the place a previous read stopped, return only what is new
from there, and return the place this read stopped. For a log the place SHALL hold the byte after
the last whole line read, that line's length and hash, and the extraction state carried across
reads. For a store it SHALL hold the last row read of the session.

#### Scenario: A log that grew

- **WHEN** a read is given the place a previous read of the same log stopped at, and the log has
  lines after it
- **THEN** only those lines are read, and the messages they state are returned with the place after
  them

#### Scenario: A log rewritten since

- **WHEN** the log is shorter than the place, or the bytes at the place no longer hash the same
- **THEN** the log is read from its start, and a message already returned is not returned twice

#### Scenario: A line still being written

- **WHEN** the log ends in a line without its line feed
- **THEN** that line is left for a later read, and the place stops before it

#### Scenario: A store that grew

- **WHEN** a read is given the place of a previous read of a store, and the store holds rows after
  it
- **THEN** only those rows are read, and a message already returned is not returned again

#### Scenario: A store row changed in place

- **WHEN** a row before the place changed in place
- **THEN** it is not read again: the client changes only the flags that say which stored copy of a
  message stands, and a message's text does not change

#### Scenario: A Codex completed item carried in the place

- **WHEN** a Codex completed item was carried in the place, and a later read holds the message it
  completes
- **THEN** the message is returned with the item's id and time, and the place holds the item's id,
  time and a fingerprint of its text, never the text

#### Scenario: A Codex message waiting for its completed item

- **WHEN** a message is returned without its completed item
- **THEN** the place carries a fingerprint of its text, never the text

#### Scenario: A Codex message completed after it was returned

- **WHEN** a completed item arrives for a message an earlier read already returned
- **THEN** no message is returned for it, the item is matched to the fingerprint of the message
  already returned and dropped, and the read goes on, because a read that stopped would fail every
  later read of the same bytes

#### Scenario: A Codex completed item whose text differs from the waiting message

- **WHEN** a completed item arrives in a later read for a message already returned, and its text
  differs from that message's
- **THEN** extraction stops with an error naming the completed item
