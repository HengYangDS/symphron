## MODIFIED Requirements

### Requirement: Words are redacted before they are stored

The words and question stores SHALL replace every secret a scanner reports, including a match crossing the join of two batched texts, with a mark naming the rule before writing, and SHALL write nothing when the scan cannot run, the report is not findings, or a reported secret is placed nowhere. A store SHALL scan in declared batches, apply every reported secret to every text scanned, scan a control reply's question with its text, and use the product's own configuration, ignoring allow comments.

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

#### Scenario: A secret crossing the join between two texts

- **WHEN** the scanner reports a secret whose match spans the end of one text of a batch and the
  start of the next
- **THEN** each text is stored with the part of that match inside it replaced by the mark, and
  each entry's redacted count includes that place

#### Scenario: A report the scanner cannot give in the declared shape

- **WHEN** the scanner's report is not a list of findings, or a finding lacks its secret or its rule
- **THEN** the store stops with an error saying the report cannot be used and writes nothing

#### Scenario: A reported secret in no scanned text

- **WHEN** the scanner reports a secret that occurs in none of the scanned texts, neither whole in
  one nor across the join between two
- **THEN** the store stops with an error naming the scanner, without repeating the secret, and
  writes nothing

### Requirement: The agreement state is computed from the three inputs

The state of each version of a reading SHALL be computed only from the words ledger, the question log and the readings ledger, and SHALL carry the evidence of each confirmation or correction. Answers SHALL be matched on their whole text, trimmed, with whitespace runs collapsed, trailing sentence punctuation dropped and letter case folded, against one list of confirming answers that serves a control reply and a typed message alike.

#### Scenario: A version never shown

- **WHEN** no restatement or question in the question log names a version
- **THEN** its state is not yet restated

#### Scenario: A version shown and not yet answered

- **WHEN** a question or restatement names a version and no answer to it is in the words ledger
- **THEN** its state is awaiting an answer

#### Scenario: Shown long ago and never answered

- **WHEN** at least the configured number of the person's messages came after the restatement of a version and none answered it
- **THEN** its state is not contradicted, shown apart from confirmed

#### Scenario: Confirmed through a control

- **WHEN** a control answer later than the reading answers a question naming that version with a confirming option
- **THEN** its state is confirmed, with the answer's record and hash, the question and the version's hash as evidence

#### Scenario: Corrected through a control

- **WHEN** a control answer to a question naming a version is neither a confirming nor a rejecting option
- **THEN** its state is corrected, with the answer as evidence

#### Scenario: Rejected without a correction

- **WHEN** a control answer to a question naming a version is a rejecting option
- **THEN** the version is void, unless a later answer binds it again

#### Scenario: A later answer to the same version

- **WHEN** two answers bind one version and one of them is later
- **THEN** the later answer's state holds, whether both are control answers, both typed messages, or one of each

#### Scenario: Two answers at the same moment

- **WHEN** two answers bind one version at the same moment and would give it different states
- **THEN** the computation stops with an error naming both

#### Scenario: An answer not later than its question or reading

- **WHEN** an answer's time is not strictly later than the question it answers, or the question's time is not strictly later than the version it names
- **THEN** the answer confirms nothing

#### Scenario: Two questions with the same text

- **WHEN** an answer names a question text that was asked more than once before it and does not name the call that asked it
- **THEN** the answer binds nothing and is reported as to verify

#### Scenario: A cancelled answer

- **WHEN** a control answer is one the conventions list as leaving the version unchanged
- **THEN** the version keeps its state

#### Scenario: An answer whose origin is not shown

- **WHEN** a control answer is not stored as a control reply of the person, or a typed confirmation is not the person's own words
- **THEN** it confirms nothing

#### Scenario: A control reply that lacks its question

- **WHEN** a words entry is stored as a control reply but lacks its question text or its control name
- **THEN** the computation stops with an error naming the entry

#### Scenario: A question that names more than one version

- **WHEN** a question's text names more than one version of a reading
- **THEN** no answer through it binds a version, and the answer is reported as to verify on each stored version the text names

#### Scenario: An answer to an older version

- **WHEN** an answer names an older version of an entry that has a newer version
- **THEN** the newer version's state does not change

#### Scenario: A typed confirmation right after one restatement

- **WHEN** the person's own message, the first after an assistant record that restated exactly one version, is a confirming answer
- **THEN** that version is confirmed by typing, with the message as evidence

#### Scenario: A typed confirmation that cannot be bound to one version

- **WHEN** the confirming message follows a record that restated more than one version, or is not the person's own words, or is not the first message after it
- **THEN** no version is confirmed by it

#### Scenario: A typed message that only starts like a confirmation

- **WHEN** a typed message's whole text is not a confirming answer, but begins with one, in another word or in a sentence of its own
- **THEN** it confirms nothing

#### Scenario: A restatement wrapped between two Chinese characters

- **WHEN** the stored reading and a restatement hold the same text and the restatement wraps between two Chinese characters
- **THEN** the restatement holds the reading

#### Scenario: An answer that may belong to another question

- **WHEN** a button answer follows a reply whose text, anywhere since the person's previous message, also asked a question
- **THEN** the answer confirms nothing and is reported as to verify

#### Scenario: A form answer after another question

- **WHEN** an answer of a control whose criteria say its record answers several questions follows a reply that also asked a question
- **THEN** it binds the version its question names

#### Scenario: An entry that cannot be read safely

- **WHEN** a ledger entry lacks a field the computation needs, has a field of the wrong type, or carries a hash that is not the hash of its text
- **THEN** the computation stops with an error naming the entry

#### Scenario: A hand-written state

- **WHEN** a version has no answer in the words ledger bound to a question or restatement in the question log
- **THEN** it is not shown as confirmed, whatever any other file says

#### Scenario: An answer in another letter case

- **WHEN** a typed confirmation, a control answer, an approval answer or a cancellation is written in a different letter case from its entry in the answer list
- **THEN** it matches that entry: `yes` or `YES` confirms or approves, `NO` rejects, and `skip` leaves the version unchanged

#### Scenario: A question-log row the computation cannot read safely

- **WHEN** a question-log row's kind is neither a question nor a restatement, or its control or call id is present but not a non-empty string
- **THEN** the computation stops with an error naming the entry

#### Scenario: A version waiting on an unverified answer is not promoted

- **WHEN** a version awaiting an answer has an unverified answer recorded to verify, or the person's first message after its latest restatement is a typed rejecting answer
- **THEN** it stays awaiting an answer and is not shown as not contradicted

### Requirement: Confirming a reading does not approve an action

A version that authorizes a hard-to-undo action SHALL show approval not granted until an approval of that action is recorded, and confirmation of the reading SHALL never count as that approval. The latest answer to an approval question SHALL decide: a confirming option grants approval, any other answer shows not granted with that answer as evidence, and a version whose state is void or corrected shows not granted.

#### Scenario: Confirmed but not approved

- **WHEN** a version that authorizes a hard-to-undo action is confirmed and no approval question for it was answered
- **THEN** its state is confirmed with approval not granted

#### Scenario: An approval question that names more than one thing

- **WHEN** an approval question names a second action or another reading, or was asked before the version existed
- **THEN** no approval is recorded from its answer

#### Scenario: Approved

- **WHEN** an approval question naming that version's action was answered with a confirming option
- **THEN** approval not granted is no longer shown, with the answer as evidence

#### Scenario: A later answer refuses the action

- **WHEN** an approval question was answered with a confirming option and a later approval question for the same version is answered with any other option, such as `No` or `Cancel`
- **THEN** approval is not granted, with the later answer as evidence

#### Scenario: An approval question answered without the approving option

- **WHEN** an approval question for a version is answered with an option not on the approving list
- **THEN** approval is not granted, with that answer as evidence

#### Scenario: Approved then the reading is rejected

- **WHEN** a version whose action was approved later becomes void or corrected
- **THEN** approval is not granted

### Requirement: A record body is read by its grammar

The body reader SHALL return each item of a record body with its identifier, level, effect state and labelled fields, in the colon form or the bold form, and SHALL stop with an error on a heading or field it cannot read. Field values SHALL carry no trailing whitespace, and a section heading or grammar field indented up to three spaces SHALL be read as one. An item whose identifier no marker can name SHALL be read, and the projection SHALL show its reading as one that cannot be confirmed.

#### Scenario: An item with its fields

- **WHEN** a body holds an item heading with an identifier, a level and a state, followed by labelled fields
- **THEN** the item is returned with those values and each field's text

#### Scenario: A field in the bold form

- **WHEN** a grammar field is written `- **Reading（inference, likely）** — text` or `- **Words** — text`
- **THEN** it is returned as that field, with the qualifier in parentheses dropped, like its colon form

#### Scenario: A heading the grammar does not know

- **WHEN** a heading of item depth, whatever space follows its marks, does not have an identifier, a known level and a known state
- **THEN** reading stops with an error naming the line

#### Scenario: A heading identifier no marker can name

- **WHEN** an item heading's identifier is not of the form the markers name
- **THEN** the item is read, and the projection shows its reading as one that cannot be confirmed, naming the identifier

#### Scenario: An identifier or a grammar field given twice

- **WHEN** two items share an identifier, or one item gives its words, reading or relations twice, or gives an empty reading
- **THEN** reading stops with an error naming the line

#### Scenario: A body that is not text

- **WHEN** the body is not UTF-8 text
- **THEN** reading stops with an error

#### Scenario: Trailing whitespace on a field line

- **WHEN** a field line or a continued line of a field ends with spaces
- **THEN** the stored value has no trailing whitespace, and the reading's hash covers the trimmed value

#### Scenario: A section heading or field indented up to three spaces

- **WHEN** a section heading, or a grammar field line after an open field, is indented by one to three spaces
- **THEN** the section closes the item, and the field is read as that item's field
