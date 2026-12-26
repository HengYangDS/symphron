## ADDED Requirements

### Requirement: A stored ledger entry can be withdrawn

A record SHALL keep a withdrawals ledger, append-only and chained like its other ledgers. A
withdrawal SHALL name the ledger it applies to (`words` or `questions`), the record id of the
entry, its time and its writer. A withdrawal SHALL cover every row of that message in that ledger.
The withdrawn rows SHALL stay in their ledger unchanged.

#### Scenario: The withdrawals ledger is chained

- **WHEN** a line of the withdrawals ledger is edited afterwards
- **THEN** verification reports the first line that does not fit

#### Scenario: A stored entry is withdrawn

- **WHEN** `symphron entry withdraw` names a ledger and a message id that ledger holds
- **THEN** one withdrawal is appended to the withdrawals ledger, the words and question ledgers
  keep their bytes, and the command reports the withdrawal

### Requirement: A withdrawal is refused when it cannot name a stored entry

`symphron entry withdraw` SHALL refuse a ledger other than `words` or `questions`, a message id
that ledger holds no row for, a message already withdrawn, and a writer given as only one of
`--agent` and `--session`; a refusal SHALL write nothing.

#### Scenario: A message the ledger does not hold

- **WHEN** `symphron entry withdraw` names a message id no row of the named ledger holds
- **THEN** it refuses, writes nothing, and names the ledger and the message

#### Scenario: An entry withdrawn twice

- **WHEN** `symphron entry withdraw` names a ledger and message id already withdrawn
- **THEN** it refuses, writes nothing, and the withdrawals ledger still holds one withdrawal for it

### Requirement: Readers ignore a withdrawn entry

Every reader of the words and question ledgers SHALL ignore the rows of a withdrawn message: the
agreement state, quote evidence, the projection, destination listing and recording a destination.
A withdrawn message extracted again SHALL add nothing and stay withdrawn.

#### Scenario: A withdrawn question and answer no longer decide a reading

- **WHEN** a question naming a reading version and the control answer to it are withdrawn
- **THEN** the agreement state of that version is computed as if neither had been shown or given

#### Scenario: A withdrawn word is not evidence

- **WHEN** an item quotes words that only a withdrawn words entry holds
- **THEN** the quote is reported as found nowhere

#### Scenario: A withdrawn message needs no destination

- **WHEN** one of the person's own typed messages is withdrawn
- **THEN** destination listing no longer lists it, and recording a destination for it is refused

#### Scenario: A withdrawn message extracted again

- **WHEN** the messages of a session are extracted again after one of them was withdrawn
- **THEN** the store adds no row for it and it stays withdrawn
