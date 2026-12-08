# record Specification

## Purpose

The record keeps a person's own words verbatim and the log of what each agent showed them, in append-only ledgers that show any later change. The confirmation state is rebuilt from these, so they must never be rewritten.

## Requirements

### Requirement: A ledger shows any change made to it

A record file SHALL be an append-only ledger in which each line names the hash of the line before it, and verifying it SHALL report the first line that does not fit the chain.

#### Scenario: An intact ledger

- **WHEN** a ledger written only by appends is verified
- **THEN** verification reports no fault and the number of lines

#### Scenario: A line edited afterwards

- **WHEN** one line of a ledger is changed after it was written
- **THEN** verification reports the line after it as the first that does not fit

#### Scenario: A line removed

- **WHEN** a line in the middle of a ledger is removed
- **THEN** verification reports the line that followed it as the first that does not fit

#### Scenario: The last line edited or removed

- **WHEN** the last line of a ledger is changed with its link kept, or removed
- **THEN** verification reports that the ledger does not match the line count and last hash recorded at the last append

#### Scenario: A line that is not an entry

- **WHEN** a ledger holds a line that is not a JSON object with the expected fields
- **THEN** verification reports that line

### Requirement: Appends to a ledger do not interleave

Appending to a ledger SHALL hold an exclusive lock on it, so that concurrent writers each extend the chain from the line written before them.

#### Scenario: Two writers at once

- **WHEN** two processes append entries to the same ledger at the same time
- **THEN** every entry is present once and the ledger verifies

#### Scenario: A batch that cannot be written

- **WHEN** one entry of a batch cannot be encoded
- **THEN** no line of the batch is written and the ledger still verifies

### Requirement: Words are stored once and never rewritten

The words ledger SHALL store each extracted message once under its key, and SHALL refuse a message whose key is stored with different text.

#### Scenario: The same extraction stored twice

- **WHEN** the messages of one extraction are stored and then stored again
- **THEN** the second store adds nothing and reports every message as already present

#### Scenario: A message that comes back with different text

- **WHEN** a message is stored whose key is present with a different text hash
- **THEN** the store stops with an error naming the key, and no line of that batch is written

#### Scenario: A button reply seen under another question

- **WHEN** a reply through a button control is stored again under the same record with a different question
- **THEN** the store stops with an error, because one record is one reply; only answers of a form are told apart by their question

#### Scenario: A copy in a forked session

- **WHEN** two messages differ only in their session
- **THEN** both are stored, each under its own session

#### Scenario: What a stored message keeps

- **WHEN** a message is stored
- **THEN** its entry holds its text, the hash of its text, its agent, session, record id, time, origin class and evidence, and for a control reply its control and question

### Requirement: The question log records what the person was shown

The question log SHALL record each restatement and each question an agent showed the person, with its place, its text and the hash of its text, and the entry and version it names.

#### Scenario: A question asked through a form

- **WHEN** an agent's record calls the form control with several questions
- **THEN** each question is logged with the control's name and its position in the record

#### Scenario: A question with buttons

- **WHEN** an agent's record offers buttons under a question
- **THEN** the question is logged once with the control's name

#### Scenario: A question in the reply text

- **WHEN** a reply text holds a sentence ending in a question mark
- **THEN** that sentence is logged as a question, with the entry and version its marker names, or as unmarked

#### Scenario: A control call refused before it was shown

- **WHEN** a control call's result is an error the criteria list as a refusal before the tool ran
- **THEN** its questions are not logged and the call is counted as refused before shown

#### Scenario: A marked restatement

- **WHEN** a reply text or a question carries a marker naming an entry and a version
- **THEN** it is logged with that entry and version

#### Scenario: Several restatements in one text

- **WHEN** one reply text holds several restatements on separate lines or after separate phrases
- **THEN** each is logged on its own, with the marker inside it or as unmarked

#### Scenario: Two versions named at once

- **WHEN** one restatement or question names more than one entry or version
- **THEN** it is logged with no entry and counted as ambiguous

#### Scenario: A question without a marker

- **WHEN** a question carries no marker
- **THEN** it is logged with no entry and counted as unmarked

#### Scenario: A restatement phrase without a marker

- **WHEN** a reply text contains a restatement phrase of the conventions but no marker
- **THEN** it is logged with no entry and reported as a restatement without a marker

#### Scenario: Text the person did not see

- **WHEN** an agent's record is a thinking block, a call of another tool, a sub-agent's record or a record the client wrote itself
- **THEN** nothing is logged for it

#### Scenario: A record that appears twice

- **WHEN** an agent's record appears twice under the same identifier and time
- **THEN** reading stops with an error, so that nothing is logged twice

#### Scenario: Questions that are not text

- **WHEN** a control call carries its questions in a shape other than a list of objects, or a question that is not text
- **THEN** reading stops with an error

#### Scenario: A block type the criteria do not know

- **WHEN** an agent's record holds a content block of a type the criteria do not list
- **THEN** reading stops with an error naming that type

### Requirement: Words are redacted before they are stored

The words store SHALL replace every secret a scanner finds in a text with a mark naming the rule before it writes the text, and SHALL write nothing when the scan cannot run.

#### Scenario: A text with a secret

- **WHEN** a message's text holds a token the scanner recognises
- **THEN** the stored text has the token replaced by a mark naming the scanner's rule, the rest of the text unchanged, the hash of the redacted text, and the number of redacted places

#### Scenario: A text without a secret

- **WHEN** the scanner finds nothing in a message's text
- **THEN** the text is stored unchanged with zero redacted places

#### Scenario: The scanner cannot run

- **WHEN** the scanner is missing or exits with an error
- **THEN** the store stops with an error and writes no line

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
