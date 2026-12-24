## MODIFIED Requirements

### Requirement: Words are stored once and never rewritten

The words ledger SHALL store each extracted message once under its key, and SHALL refuse a
message whose key is stored with different text or question. A stored message whose text or
question was redacted matches one that differs only where a mark stands. Evidence is not part of
a message's identity, and a Codex message stored under its completed item's id matches it under
its message record's id.

#### Scenario: The same extraction stored twice

- **WHEN** the messages of one extraction are stored and then stored again
- **THEN** the second store adds nothing and reports every message as already present

#### Scenario: A message that comes back with different text

- **WHEN** a message is stored whose key is present with a text other than the stored text, with
  each mark of a stored redaction standing for any text
- **THEN** the store stops with an error naming the key, and no line of that batch is written

#### Scenario: A redacted message stored again

- **WHEN** a stored message holds a redaction mark and the same message is stored again as it came
  before the redaction
- **THEN** it is the same message: the store adds nothing and reports it as present

#### Scenario: A message stored again with other evidence

- **WHEN** a stored message comes back with the same key and text but other evidence
- **THEN** it is the same message: the store adds nothing and reports it as present

#### Scenario: A Codex message stored under its completed item's id

- **WHEN** a stored Codex message was kept under the id of its completed item and comes back
  under its own message record's id and time
- **THEN** it is the same message: the store adds nothing and reports it as present

#### Scenario: A button reply seen under another question

- **WHEN** a reply through a button control is stored again under the same record with a different question
- **THEN** the store stops with an error, because one record is one reply; only answers of a form are told apart by their question and their position among the form's answers

#### Scenario: Two answers of one form whose questions redact alike

- **WHEN** two answers of one form have questions that become the same text once redacted
- **THEN** both are stored, each with its own position among the form's answers, and each matches only its own entry on a re-store

#### Scenario: A copy in a forked session

- **WHEN** two messages differ only in their session
- **THEN** both are stored, each under its own session

#### Scenario: What a stored message keeps

- **WHEN** a message is stored
- **THEN** its entry holds its text, the hash of its text, its agent, session, record id, time, origin class and evidence, for a control reply its control and question, and for an answer of a form its position among the form's answers
