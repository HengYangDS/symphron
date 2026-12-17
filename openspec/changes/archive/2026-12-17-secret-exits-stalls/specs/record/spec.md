## MODIFIED Requirements

### Requirement: Words are stored once and never rewritten

The words ledger SHALL store each extracted message once under its key, and SHALL refuse a
message whose key is stored with different text or question. For a stored message whose text or
question was redacted, a text or question that differs only where a mark stands is the same one;
any other difference is different.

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

### Requirement: Words are redacted before they are stored

The words and question stores SHALL replace every secret a scanner finds in a stored text with a
mark naming the rule before writing it, and SHALL write nothing when the scan cannot run. The
words store SHALL scan a control reply's question with its text and store it redacted. A store
SHALL scan in declared batches and apply every secret any batch reports to every text it scanned,
with the product's own scanner configuration from a private directory and ignoring allow comments
in the text.

#### Scenario: A text with a secret

- **WHEN** a message's text holds a token the scanner recognises
- **THEN** the stored text has the token replaced by a mark naming the scanner's rule, the rest of the text unchanged, the hash of the redacted text, and the number of redacted places

#### Scenario: A text without a secret

- **WHEN** the scanner finds nothing in a message's text
- **THEN** the text is stored unchanged with zero redacted places

#### Scenario: The scanner cannot run

- **WHEN** the scanner is missing or exits with an error
- **THEN** the store stops with an error and writes no line

#### Scenario: A batch of texts

- **WHEN** several texts are stored at once
- **THEN** the scanner runs once per batch of the declared size, and each text keeps its own count

#### Scenario: A batch the deadline stops

- **WHEN** the deadline passes between two batches
- **THEN** the texts of the finished batches are returned and the batches after it are not scanned

#### Scenario: A secret in a control reply's question

- **WHEN** a control reply's question holds a token the scanner recognises
- **THEN** the stored question has the token replaced by a mark naming the rule, and the entry's
  redacted count includes that place

#### Scenario: A secret another batch of the store reports

- **WHEN** one text of a store holds a secret the scanner reports, another text of the same store
  holds the same secret without context the scanner reports it by, and the two texts are scanned
  in different batches
- **THEN** both texts are stored with the secret replaced

#### Scenario: Configuration beside the process

- **WHEN** the working directory holds a scanner allowlist or ignore file, the environment names a
  scanner configuration that allows a token, or the scanned text carries the scanner's allow
  comment beside the token
- **THEN** the store still replaces the token the product's own configuration finds

### Requirement: Storing words scans only what is new

Storing words SHALL send to the secret scanner only messages not stored yet. A message already
stored SHALL be counted as present without being scanned again: one stored without a redaction is
compared whole, and one stored with a redaction is compared with each mark standing for any text.

#### Scenario: A batch stored again

- **WHEN** a batch is stored again with one new message
- **THEN** only the new message is scanned, and every stored message is reported present, a
  redacted one by matching its marks against the message's text and question

#### Scenario: A store stopped at its deadline

- **WHEN** storing words is given a deadline that passes before every new message is scanned
- **THEN** the messages scanned by then are stored and the store reports how many were stored and how many wait

#### Scenario: A stored redacted message stored again alone

- **WHEN** a message stored with a redaction is stored again without the message whose scan
  supplied the secret
- **THEN** it is counted as present, is not scanned, and the store succeeds

## ADDED Requirements

### Requirement: A redacted question still binds its control answer

A control answer SHALL bind a question in the question log when their texts are the same,
allowing that the words store and the question store redacted different secrets: in either text
each mark SHALL stand for any text.

#### Scenario: Only one of the two stores redacted the question

- **WHEN** the question in the question log and the question kept on a control answer in the
  words ledger differ only where one of them holds a redaction mark
- **THEN** the answer binds the version the question names, in either direction
