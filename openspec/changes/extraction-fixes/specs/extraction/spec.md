## MODIFIED Requirements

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
