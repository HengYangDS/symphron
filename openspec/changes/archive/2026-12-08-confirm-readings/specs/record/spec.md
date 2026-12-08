## ADDED Requirements

### Requirement: Readings are kept by version and never rewritten

The readings ledger SHALL keep each version of a reading once, with its entry, version number, text and hash, and SHALL refuse a stored version whose text changes.

#### Scenario: A new version of a reading

- **WHEN** a reading is stored under an entry and a version number not yet stored
- **THEN** it is added and the earlier versions stay as they were

#### Scenario: A stored version comes back changed

- **WHEN** a reading is stored under an entry and version already stored with a different text
- **THEN** the store stops with an error and writes nothing

### Requirement: The agreement state is computed from the three inputs

The state of each version of a reading SHALL be computed only from the words ledger, the question log and the readings ledger, and SHALL carry the evidence of each confirmation or correction.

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
- **THEN** the version is void and is not confirmed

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

#### Scenario: An answer to an older version

- **WHEN** an answer names an older version of an entry that has a newer version
- **THEN** the newer version's state does not change

#### Scenario: A typed confirmation right after one restatement

- **WHEN** the person's own message, the first after an assistant record that restated exactly one version, matches a confirming phrase
- **THEN** that version is confirmed by typing, with the message as evidence

#### Scenario: A typed confirmation that cannot be bound to one version

- **WHEN** the confirming message follows a record that restated more than one version, or is not the person's own words, or is not the first message after it
- **THEN** no version is confirmed by it

#### Scenario: A typed message that only starts like a confirmation

- **WHEN** a typed message begins with a confirming phrase that runs on into another word
- **THEN** it confirms nothing

#### Scenario: An answer that may belong to another question

- **WHEN** a button answer follows a reply whose text, anywhere since the person's previous message, also asked a question
- **THEN** the answer confirms nothing and is reported as to verify

#### Scenario: An entry that cannot be read safely

- **WHEN** a ledger entry lacks a field the computation needs, has a field of the wrong type, or carries a hash that is not the hash of its text
- **THEN** the computation stops with an error naming the entry

#### Scenario: A hand-written state

- **WHEN** a version has no answer in the words ledger bound to a question or restatement in the question log
- **THEN** it is not shown as confirmed, whatever any other file says

### Requirement: Confirming a reading does not approve an action

A version that authorizes a hard-to-undo action SHALL show approval not granted until an approval of that action is recorded, and confirmation of the reading SHALL never count as that approval.

#### Scenario: Confirmed but not approved

- **WHEN** a version that authorizes a hard-to-undo action is confirmed and no approval question for it was answered
- **THEN** its state is confirmed with approval not granted

#### Scenario: An approval question that names more than one thing

- **WHEN** an approval question names a second action or another reading, or was asked before the version existed
- **THEN** no approval is recorded from its answer

#### Scenario: Approved

- **WHEN** an approval question naming that version's action was answered with a confirming option
- **THEN** approval not granted is no longer shown, with the answer as evidence
