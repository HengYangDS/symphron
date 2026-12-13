## MODIFIED Requirements

### Requirement: The agreement state is computed from the three inputs

The state of each version of a reading SHALL be computed only from the words ledger, the question log
and the readings ledger, and SHALL carry the evidence of each confirmation or correction. Answers
SHALL be matched on their whole text, trimmed, with whitespace runs collapsed and trailing sentence
punctuation dropped, against one list of confirming answers that serves a control reply and a typed
message alike.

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

### Requirement: Readings are kept by version and never rewritten

The readings ledger SHALL keep each version of a reading once, with its entry, version number, text,
time and hash, and SHALL refuse a stored version whose text changes. The store SHALL refuse every
reading the agreement computation would refuse, and SHALL accept every reading it writes.

#### Scenario: A new version of a reading

- **WHEN** a reading is stored under an entry and a version number not yet stored
- **THEN** it is added and the earlier versions stay as they were

#### Scenario: A stored version comes back changed

- **WHEN** a reading is stored under an entry and version already stored with a different text
- **THEN** the store stops with an error and writes nothing

#### Scenario: A reading the computation would refuse

- **WHEN** a reading is stored with a time without a zone, a quote that is not text, or an identifier that is empty or holds whitespace
- **THEN** the store stops with an error and writes nothing

### Requirement: A record body is read by its grammar

The body reader SHALL return each item of a record body with its identifier, level, effect state and
labelled fields, in the colon form or the bold form, and SHALL stop with an error on a heading or
field it cannot read. An item whose identifier no marker can name SHALL be read, and the projection
SHALL show its reading as one that cannot be confirmed.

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
