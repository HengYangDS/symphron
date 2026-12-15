## ADDED Requirements

### Requirement: A session record is read from where the previous read stopped

A read of a session record SHALL accept the place a previous read stopped and return only what is new from there, together with the place this read stopped. For a log the place SHALL hold the byte after the last whole line read, that line's length and hash, and the state the agent's extraction carries across reads; for a store it SHALL hold the last row read of the session.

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
- **THEN** no message is returned for it, the item waits in the place, and the read goes on, because a read that stopped would fail every later read of the same bytes
