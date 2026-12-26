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

- **WHEN** one reply text holds several restatements on separate lines
- **THEN** each is logged on its own, with the marker inside it or as unmarked

#### Scenario: A restatement whose text holds a phrase or a question mark

- **WHEN** a reply text line holds a restatement phrase
- **THEN** the text from the first phrase to the end of the line is logged as one restatement, though it holds another restatement phrase or a question mark

#### Scenario: A question before a restatement on one line

- **WHEN** a question sentence on a reply text line comes before a restatement phrase
- **THEN** the question is logged as a question and the text from the phrase to the end of the line as the restatement

#### Scenario: A marker inside a restatement's text

- **WHEN** a restatement holds a marker right after its phrase or at its end, and another marker elsewhere in its text
- **THEN** it is logged with the entry and version of the markers outside its text, or as unmarked when there are none

#### Scenario: Two versions named at once

- **WHEN** one restatement or question names more than one entry or version
- **THEN** it is logged with no entry and counted as ambiguous

#### Scenario: A question without a marker

- **WHEN** a question carries no marker
- **THEN** it is logged with no entry and counted as unmarked

#### Scenario: A restatement phrase without a marker

- **WHEN** a reply text contains a restatement phrase of the conventions but no marker
- **THEN** it is logged with no entry and no version, and reported as a restatement without a marker; the agreement state later binds it by its text

#### Scenario: Text the person did not see

- **WHEN** an agent's record is a thinking block, a call of another tool, a sub-agent's record or a record the client wrote itself
- **THEN** nothing is logged for it

#### Scenario: A record that appears twice

- **WHEN** an agent's record appears twice under the same identifier and time
- **THEN** what it showed is logged once; when a record that asks through no control shows something else the second time, reading stops with an error

#### Scenario: Questions that are not text

- **WHEN** a control call carries its questions in a shape other than a list of objects, or a question that is not text
- **THEN** reading stops with an error

#### Scenario: A block type the criteria do not know

- **WHEN** an agent's record holds a content block of a type the criteria do not list
- **THEN** reading stops with an error naming that type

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

The body reader SHALL return each item of a record body with its identifier, level, effect state and labelled fields, in the colon form or the bold form, and SHALL stop with an error on a heading or field it cannot read. Field values SHALL carry no trailing whitespace, and a section heading or grammar field indented up to three spaces SHALL be read as one. An item whose identifier is not of the form the markers name SHALL be read like any other.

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
- **THEN** the item is read, and the projection shows its reading with its computed state like any other item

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

### Requirement: A quote is the person's words only on evidence

A quote in an item's words SHALL count as the person's words only when it is a verbatim part of a stored message whose origin is the person's own words or a control reply.

#### Scenario: A quote found in the person's own words

- **WHEN** a quote is a verbatim part of a stored message of the person's own words
- **THEN** it is verified, citing that message's record and, for one answer of a form, its question

#### Scenario: A quote found only in words of pending origin

- **WHEN** a quote is found only in stored messages whose origin is pending or relayed
- **THEN** it is not verified

#### Scenario: A quote found nowhere

- **WHEN** a quote is not a verbatim part of any stored message
- **THEN** it is not verified

### Requirement: The projection separates basis from what is to be confirmed

The projection SHALL show each item on one line under its level: the person's words between `「` and
`」`, then `→` and the agent's reading. All that the record states of the item SHALL stand before `→`:
`unverified` for words not found among the stored messages, a state of the item other than active, and
a state of the reading other than the usual one. The header SHALL say what may be acted on: the words
before `→` and confirmed readings, and the rest only in ways that can be undone.

#### Scenario: A confirmed reading

- **WHEN** an item's latest reading version is confirmed
- **THEN** the reading is shown marked confirmed

#### Scenario: A reading not yet confirmed

- **WHEN** an item's latest reading version waits for an answer or is not contradicted
- **THEN** the reading is shown with that state, and one never restated is shown without a state

#### Scenario: An unverified quote

- **WHEN** an item's quote is not verified
- **THEN** it is shown marked `unverified`, apart from the item's verified words

#### Scenario: A corrected reading

- **WHEN** an item's latest reading version is corrected or void
- **THEN** only the item's words are shown

#### Scenario: A quote inside a gloss

- **WHEN** a note stands after an item's words
- **THEN** the projection does not show the note, and the body keeps it

#### Scenario: A reading cut to its first sentence

- **WHEN** a reading has more than one sentence or is longer than its limit
- **THEN** its beginning is shown, ending in `[…]`

#### Scenario: A reading that claims a state

- **WHEN** a reading that nobody confirmed begins with `(confirmed)` or quotes words between `「` and `」`
- **THEN** the claim is shown as `[…]` and the quoted words between other quotation marks, after `→`

#### Scenario: A deferred item

- **WHEN** an item in the projection is deferred
- **THEN** its line says so before the person's words

#### Scenario: The header names its source

- **WHEN** a projection is made
- **THEN** its header names the record, and the command that prints one item in full with the times of its words

### Requirement: The projection keeps within its budget without losing what must not be cut

The projection SHALL keep within its character budget, SHALL never cut an item of a never-cut class,
and SHALL say in its header how many items are shown without their reading and how many are left out.
The reading of an item whose words are shorter than the conventions' `telling_words` SHALL not be given
up.

#### Scenario: Within budget

- **WHEN** the full projection fits the budget
- **THEN** nothing is given up, and the header counts nothing as given up

#### Scenario: Over budget

- **WHEN** the full projection is over the budget
- **THEN** readings of items whose words tell are given up before any item is left out, both from the lowest class first, and the header gives both counts

#### Scenario: An item with no words

- **WHEN** an item has no quoted words
- **THEN** its reading is never shortened away, and if it has no reading either, a line says that no words were recorded

#### Scenario: Never-cut classes over budget

- **WHEN** the items of the never-cut classes alone exceed the budget
- **THEN** all of them are kept, without the readings of those whose words tell, and the header says the budget was exceeded

#### Scenario: Words that do not tell

- **WHEN** an item's words are "go on" and the budget has room for its line
- **THEN** its reading is shown, though readings of items with telling words were given up

### Requirement: Evidence of a confirmation holds what was shown

A marked restatement SHALL bind to a version only when its text holds the version's text, an unmarked restatement SHALL bind only when its body equals the version's text with whitespace runs collapsed, a question-log entry whose text names another version than its fields SHALL stop the computation, and a typed confirmation SHALL not count when another message of the person carries the same moment.

#### Scenario: A restatement without the version's text

- **WHEN** a restatement names a version but does not hold its text
- **THEN** the version is not restated by it

#### Scenario: An unmarked restatement whose body differs from the version's text

- **WHEN** an unmarked restatement's body, with whitespace runs collapsed, differs from a version's text
- **THEN** it does not bind to that version

#### Scenario: A question whose text and fields disagree

- **WHEN** a question-log entry's marker names another version than its entry and version fields
- **THEN** the computation stops with an error

#### Scenario: Two messages at one moment

- **WHEN** a typed confirmation shares its time with another message of the person in the same session
- **THEN** it confirms nothing

#### Scenario: A time without a zone

- **WHEN** a ledger entry carries a time without a zone
- **THEN** the computation stops with an error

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

### Requirement: A reader sees whole appends only

Reading a ledger SHALL return the entries its head commits and nothing after them; the next append SHALL set aside bytes left after the committed entries before it writes.

#### Scenario: An append interrupted before its head

- **WHEN** lines were appended to a ledger but its head was not written
- **THEN** readers see the entries of the last whole append, verification reports the lines after the head, and the next append moves those lines to a file beside the ledger and continues the chain

#### Scenario: A ledger whose head is gone

- **WHEN** a ledger has lines but no head
- **THEN** reading and appending report a fault

### Requirement: A writer waits for the lock only so long

Appending SHALL give up with an error when another writer holds the ledger's lock longer than the configured wait.

#### Scenario: A lock held too long

- **WHEN** another process holds a ledger's lock beyond the wait
- **THEN** the append fails without writing, within about the wait

### Requirement: Reading versions are numbered under the lock

A new version of a reading SHALL be numbered from the entries read under the readings ledger's lock, so that two projections at once store one version of the same text.

#### Scenario: Two projections store the same new reading

- **WHEN** a projection finds a reading already stored by another between its own read and its append
- **THEN** it stores nothing

### Requirement: The projection's work grows with the body, not with its square

The projection SHALL compute each item's lines once and fit the budget from their lengths.

#### Scenario: A large body

- **WHEN** a body of three thousand items is projected into the default budget
- **THEN** the projection takes well under the prompt hook's timeout

### Requirement: A record is created by the product

`symphron record init` SHALL write a record's declaration, create its ledgers folder, import an
existing body or create an empty ledger with `--new`, write the generated body, and print the
record's name, body path, scope, session ids and conversation ids. It SHALL require a scope, a
session id or a conversation id, and SHALL check the complete configuration before writing a file.

#### Scenario: A new record over an existing body

- **WHEN** `record init --body PATH --scope DIR` runs over a Markdown body the person already keeps
- **THEN** the declaration names the body by its absolute path and the scope, the items ledger
  holds version 1 of each item, `body.before-items.md` holds the original bytes read-only, and the
  body is the generated text

#### Scenario: A new empty record

- **WHEN** `record init --body PATH --new --scope DIR` runs with a PATH that does not exist
- **THEN** the declaration names the body, the items ledger is empty, and the body holds the
  generated header alone

#### Scenario: A missing body without --new

- **WHEN** `record init --body PATH --scope DIR` runs and PATH does not exist and `--new` is not
  given
- **THEN** the command stops with an error naming the path and writes nothing

#### Scenario: --new over an existing body

- **WHEN** `record init --body PATH --new --scope DIR` runs and PATH exists
- **THEN** the command stops with an error naming the path and writes nothing

#### Scenario: A new record narrowed to sessions with no scope

- **WHEN** `record init --body PATH --session ID` runs with no `--scope`
- **THEN** the declaration names the body and the session, and the record serves exactly that session

#### Scenario: A new record narrowed to a conversation

- **WHEN** `record init --body PATH --conversation ID` runs with no `--scope`
- **THEN** the declaration lists the id under `conversations`, and the record serves each session
  whose client states that conversation id

#### Scenario: Neither scope nor session

- **WHEN** `record init --body PATH` runs with no `--scope`, no `--session` and no `--conversation`
- **THEN** the command stops with an error and writes nothing

#### Scenario: A session another record serves

- **WHEN** a session or conversation id given to `record init` is listed by a record in force
- **THEN** the command refuses, naming that record, and writes nothing

#### Scenario: A declared budget

- **WHEN** `record init` runs with `--budget N`
- **THEN** the declaration names the budget and the projection keeps within it

#### Scenario: A body that cannot be used

- **WHEN** the body path is not absolute, is not UTF-8 text, or holds a heading or field the body
  grammar refuses
- **THEN** the command stops with an error naming the path or line and writes nothing

#### Scenario: A scope another record holds

- **WHEN** the scope is inside another record's scope or holds it
- **THEN** the command refuses, naming both records, and writes nothing

#### Scenario: A name whose ledgers folder another record already holds

- **WHEN** the chosen name's default ledgers folder is the ledgers a declared record names
- **THEN** the command refuses naming both records, the configuration and the record's adoption note
  hold what they held before, and the ledgers folder is not created

### Requirement: A record declares where it is in force

A record SHALL declare one or more absolute directories as its scope, and MAY name session ids that
narrow the served set to those sessions. A record without a scope SHALL serve the sessions it names,
so that a declaration written before scopes existed keeps serving them.

#### Scenario: A record with a scope

- **WHEN** a record declares a scope and no session ids
- **THEN** a session whose working directory lies inside the scope is served, and one outside it is
  not

#### Scenario: A record with a scope and session ids

- **WHEN** a record declares both a scope and session ids
- **THEN** only the sessions it names, and only while their working directory lies inside the scope,
  are served

#### Scenario: A record written before scopes existed

- **WHEN** a record names session ids and no scope
- **THEN** it serves exactly those sessions, as it did before this capability, and no other

### Requirement: A record's state is reported

`symphron record status` SHALL report, for each record, the body's path and declared and current
hashes, item counts by state, the last update's time and outcome, the last delivery's time and
size, the agents reached, and the counts of own typed messages with a destination, without one, and
decided by a rule. Item counts and defects SHALL be read from the items ledger. Two times SHALL be
in host local time with UTC offset; status files and the delivery log keep UTC.

#### Scenario: A record nothing has served yet

- **WHEN** `record status` runs on a record that has never been delivered
- **THEN** it reports the body's hashes, the item counts, that no delivery was made, and the agents
  reached

#### Scenario: A body changed outside the product

- **WHEN** the body's text no longer matches the text the items ledger generates
- **THEN** the report shows both hashes and a fault line naming the first changed line

#### Scenario: A record without an items ledger

- **WHEN** `record status` runs on a record whose items ledger does not exist
- **THEN** it reports a fault naming `symphron record import --record NAME` and lists no item count

#### Scenario: A record past its end date

- **WHEN** a record's end date has passed
- **THEN** it is reported expired, with the one command that extends it

#### Scenario: The report's times

- **WHEN** a record's ledgers were updated and its projection was delivered
- **THEN** the report states the update's time and the delivery's time as the local date, time and
  UTC offset, and the files keep them in UTC

#### Scenario: A stored time the hook did not stamp

- **WHEN** a status file or the delivery log holds a time that is not in the hook's stamp form
- **THEN** the report shows it as stored

#### Scenario: Destination counts

- **WHEN** the record's words ledger holds own typed messages with a destination, without one, and decided by a rule
- **THEN** the report states those three counts and does not count control answers, relayed or pending-origin words

### Requirement: An item in force states the fields its level requires

The item commands SHALL check that a projected result states every field its level requires, and
the fields each level requires SHALL be declared in the body conventions. A value starting with
`none` counts as present; an empty value counts as missing; an unprojected item is not checked.
`symphron record status` SHALL list every projected ledger item lacking a required field or whose
Plan names no file or does not name it, and say `body defects: none` when none is found.

#### Scenario: An item in force that lacks a required field

- **WHEN** an active task states no Carrier and no Plan, and an active constraint states no Held by
- **THEN** the report states the count and lists `T-1 (task) lacks Carrier`, `T-1 (task) lacks Plan`
  and `C-1 (constraint) lacks Held by`

#### Scenario: A required field written as none

- **WHEN** a required field's value begins with `none`
- **THEN** the field counts as present, its reason included

#### Scenario: An item whose state is not projected

- **WHEN** a task is done and lacks its required fields
- **THEN** it is not checked and no defect is reported for it

#### Scenario: A body with no defects

- **WHEN** every item in force states its required fields and each Plan names its item
- **THEN** the report states `body defects: none`

### Requirement: A Plan names the item it serves

When a projected item's Plan's first word ends in `.md`, `record status` SHALL read that path
relative to the repository root above the body — the first ancestor holding `.git`, else the body's
own folder — and SHALL list the item when the file cannot be read or does not state the item's
identifier as a whole token. A Plan whose first word does not end in `.md` names no file and SHALL
be listed.

#### Scenario: A Plan that does not name the item

- **WHEN** an active task's Plan reads `notes/plan.md` and that file does not name `T-1`
- **THEN** the report lists `T-1 (task) Plan notes/plan.md does not name it`

#### Scenario: A Plan naming another identifier

- **WHEN** the file states `T-10` and not `T-1`
- **THEN** the Plan does not name `T-1` and the defect is listed

#### Scenario: A Plan that names the item

- **WHEN** the file a Plan names states `T-1` as a whole identifier
- **THEN** the Plan is not a defect

### Requirement: A file the product keeps is replaced in one step

Every file the product writes whole SHALL be replaced in one step, with its new content on disk
before it replaces the old, so that a reader sees the old content or the new and never a part.

#### Scenario: A write that fails

- **WHEN** the new content cannot be written or cannot replace the old
- **THEN** the old content stays as it was and no scratch file is left beside it

### Requirement: A replaced file keeps its link and its permission bits

When the product replaces a file that is a symbolic link, it SHALL write the file the link points
to and keep the link. A file that exists SHALL keep its permission bits, and a file the product
creates SHALL be readable and writable only by its owner.

#### Scenario: A configuration kept as a link

- **WHEN** the configuration file is a symbolic link to a file elsewhere and `record init` or
  `record extend` writes it
- **THEN** the configuration file is still that link, and the file it points to holds the new
  declaration

#### Scenario: A configuration with its own permission bits

- **WHEN** the configuration file exists with permission bits the person chose and the product
  writes it
- **THEN** it keeps those permission bits

#### Scenario: A file the product creates

- **WHEN** the product writes a configuration, adoption note, head, status, cursor, place or
  delivery log that did not exist
- **THEN** only its owner can read or write it

### Requirement: A redacted question still binds its control answer

A control answer SHALL bind a question in the question log when their texts are the same,
allowing that the words store and the question store redacted different secrets: in either text
each mark SHALL stand for any text.

#### Scenario: Only one of the two stores redacted the question

- **WHEN** the question in the question log and the question kept on a control answer in the
  words ledger differ only where one of them holds a redaction mark
- **THEN** the answer binds the version the question names, in either direction

### Requirement: Record identity follows the disk's letter case

Record names and ledgers folders SHALL be unique under case folding, so that two records differing
only in letter case are refused. A scope, body or ledgers path that exists SHALL be compared with
its symbolic links resolved and spelled as the disk holds it.

#### Scenario: Two records whose names differ only in case

- **WHEN** a configuration declares a record `NOTES` and a record `notes`, or `record init` is
  given a name another record holds in other letter case
- **THEN** the configuration is a fault naming the second record, or the command refuses and
  writes nothing

#### Scenario: Two records whose ledgers folders differ only in case

- **WHEN** two records name ledgers folders whose paths differ only in letter case
- **THEN** the configuration is a fault naming both records

#### Scenario: A scope typed in another letter case

- **WHEN** the disk ignores letter case, the scope directory exists as `Projects`, and the
  declaration or `record init` spells it `projects`
- **THEN** the record holds the scope spelled as the disk holds it, and serves a session whose
  working directory is that directory

### Requirement: A store refuses an entry the state computation refuses

The words store and the question store SHALL check every entry they are about to append with the
agreement state computation's own entry checks: each required field present with its type, a hash
that is the hash of the text, and a time with a zone. A refused entry SHALL raise the computation's
fault naming the entry, and no line of that batch SHALL be written.

#### Scenario: A message whose time has no zone

- **WHEN** a message whose timestamp carries no zone is stored in the words ledger
- **THEN** the store raises the state fault naming the entry and writes no line

#### Scenario: A question whose time has no zone

- **WHEN** a logged question whose timestamp carries no zone is stored in the question ledger
- **THEN** the store raises the state fault naming the entry and writes no line

### Requirement: A destination is recorded for each of the person's typed messages

The record SHALL keep a destinations ledger whose entries name a message by its id and text
hash and give its destination: an item id of the body, or none with a reason code from the
conventions' list. Only own typed messages (source `own`, no control answer) need one. The latest
entry for a message SHALL be in force and earlier entries SHALL stay. An entry names its writer (a
rule with version, or an agent with client and session) and its UTC time.

#### Scenario: A message merged into an item

- **WHEN** an agent records a destination pointing the message at an item id the body holds
- **THEN** the ledger holds one entry for the message with that item, the agent, its session and the UTC time

#### Scenario: A message that is not a request

- **WHEN** an agent records a destination of none with a reason code the conventions list
- **THEN** the ledger holds one entry for the message with that reason and no item

#### Scenario: A later destination for one message

- **WHEN** a message has an entry and another entry is recorded for it
- **THEN** the later entry is in force and the earlier entry stays in the ledger

#### Scenario: Messages that need no destination

- **WHEN** the ledger holds a control answer, a relayed message and a pending-origin message
- **THEN** none of them is listed as without a destination and none is counted

#### Scenario: A message that is in no words ledger

- **WHEN** a destination names a message id and hash the words ledger does not hold
- **THEN** it is refused naming the message and no line is written

#### Scenario: An item the body does not hold

- **WHEN** a destination names an item id the body does not hold
- **THEN** it is refused naming the item and no line is written

#### Scenario: A reason code outside the conventions

- **WHEN** a destination of none names a reason code not in the conventions' list
- **THEN** it is refused naming the code and no line is written

### Requirement: The acknowledgement rule writes destinations at the end of a turn

After a turn's words are stored, the hook SHALL apply the acknowledgement rule to each own typed
message without a destination: when the text with whitespace removed, every character of Unicode
general category `P` dropped and letter case folded is in the conventions' word list within its
length limit, the hook SHALL append a destination of none with reason `acknowledgement`, naming
the rule and its version. Other texts
SHALL stay undestined, and a destined message SHALL not get another entry.

#### Scenario: A listed acknowledgement

- **WHEN** the person typed a text in the acknowledgement list, such as `继续` or `OK`, and it has no destination
- **THEN** the rule writes one entry of none with reason `acknowledgement`, naming the rule and the version the conventions state

#### Scenario: A listed acknowledgement with punctuation

- **WHEN** the person typed a listed word with punctuation, such as `继续推进。`, and it has no destination
- **THEN** the rule writes one entry of none with reason `acknowledgement`, naming the rule and the version the conventions state

#### Scenario: A text outside the list

- **WHEN** the person typed a text whose form with whitespace and punctuation removed and letter case folded is not in the list, or is longer than the limit
- **THEN** the rule writes nothing for it

#### Scenario: A message already destined

- **WHEN** a message in the list already has a destination
- **THEN** the rule writes nothing for it

#### Scenario: The rule version changes

- **WHEN** the conventions change the list or the rule version
- **THEN** later rule entries carry the new version and earlier entries keep the version they were written with

### Requirement: The projection lists the person's messages without a destination

The projection SHALL be preceded, where the budget leaves room, by a section for own typed messages
without a destination: those of the session it is made for since destinations were enabled, the most
recent up to the conventions' limit with id, local time and excerpt; the command that sets one, with
the agent and session filled in; and the count of all others with `destination list`. With none the
section is absent.

#### Scenario: A new message without a destination

- **WHEN** a prompt brings a projection and the person's message stored after the record's mark has no destination
- **THEN** the section lists it with its id, local time and excerpt, and names the `destination set` command

#### Scenario: Messages the rule or an agent destined

- **WHEN** a new message has a destination entry
- **THEN** the section does not list it

#### Scenario: More new messages than the limit

- **WHEN** more new messages are without a destination than the limit
- **THEN** the section lists the most recent up to the limit and names the count of the earlier ones with the `destination list` command

#### Scenario: Messages that predate the mark

- **WHEN** the words ledger holds own typed messages without a destination that were stored before the record's mark
- **THEN** the section names their count and the `destination list` command and does not list them

#### Scenario: Nothing without a destination

- **WHEN** every own typed message has a destination and none is older
- **THEN** the projection has no such section

#### Scenario: The budget leaves no room

- **WHEN** the body's projection fills the budget
- **THEN** the items are shortened and cut by the body's own rules and the section is omitted instead of displacing an item

#### Scenario: Messages typed in other sessions

- **WHEN** messages typed in two other sessions have no destination
- **THEN** the section states their count and the `destination list` command, and shows no part of them

### Requirement: The destination command records and lists destinations

`symphron destination set --record NAME --message ID (--item ITEM | --none REASON) --agent AGENT
--session ID` SHALL append a destination for the own typed message under that id, refusing without
writing for an unknown record, an unknown or ambiguous message, an item outside the body or a
reason outside the conventions. `symphron destination list [--record NAME] [--limit N]` SHALL
apply the rule and print remaining undestined messages oldest first, at most N, with id, client,
time and text.

#### Scenario: An agent sets a destination

- **WHEN** `destination set` names a stored own typed message, an item of the body, an agent and a session
- **THEN** one entry is appended and the command exits 0

#### Scenario: A refusal writes nothing

- **WHEN** `destination set` is refused for an unknown record, an unknown or ambiguous message, an item outside the body or a reason outside the conventions
- **THEN** the command exits non-zero with a message naming the offending thing and the destinations ledger is unchanged

#### Scenario: Listing after the rule

- **WHEN** `destination list` runs on a record whose undestined messages include a listed acknowledgement
- **THEN** the rule's entry is written and the message is not listed, and the remaining messages are listed oldest first

#### Scenario: The list limit

- **WHEN** `destination list --limit N` runs and more than N messages remain undestined
- **THEN** at most N messages are printed

#### Scenario: Nothing left to list

- **WHEN** every own typed message has a destination
- **THEN** the command prints that none is without a destination and exits 0

### Requirement: Items are kept in an items ledger by version

Each record SHALL keep `items.jsonl` beside its ledgers, one entry per item version. An entry SHALL
hold the item's identifier, version, level, state, every field except `Reading`, the action
(`create`, `change`, `state`, `withdraw`, `split`), its UTC time and writer, and MAY state
`applies`, a list of patterns. The latest version SHALL be in force and earlier versions SHALL stay;
versions start at 1 and increase by one. Another kind of entry is skipped; a malformed item entry
stops the read.

#### Scenario: A new item

- **WHEN** an item is added
- **THEN** the ledger holds version 1 with action `create`, its level and state, its fields, its
  UTC time and its writer

#### Scenario: An item that states where it applies

- **WHEN** an item version states `applies`
- **THEN** the entry holds the patterns and the generated body shows `- Applies to:` with them

#### Scenario: A later version of an item

- **WHEN** an item's state, level or fields change
- **THEN** the ledger holds the next version of that identifier, the version is in force, and the
  earlier version stays

#### Scenario: A version written twice

- **WHEN** an append would write an identifier and version already in the ledger
- **THEN** it is refused and no line is written

#### Scenario: An entry the reader cannot read

- **WHEN** the ledger holds an item entry lacking its identifier, version, level, state, fields,
  action, time or writer, or holding one of the wrong type
- **THEN** reading stops with an error naming the entry

### Requirement: Item commands validate before appending

`symphron item` SHALL provide `add`, `change`, `read`, `state`, `withdraw`, `split` and `list`.
Each command SHALL require a declared record in force and SHALL validate the whole change before
writing; a refusal names the offending value and writes nothing. A new identifier SHALL match
the marker pattern and SHALL be unused. A projected result SHALL state its level's required
fields, checked at write time.

#### Scenario: Adding an item

- **WHEN** `item add` names a new identifier, a level and a state the conventions know, fields and
  a reading
- **THEN** version 1 is appended and the reading is stored as the next reading version

#### Scenario: Adding an item without an identifier or level the conventions know

- **WHEN** `item add` names an identifier the marker cannot name, a level or state outside the
  conventions, or an identifier already written
- **THEN** it is refused naming the value and no line is written

#### Scenario: An item missing a field its level requires

- **WHEN** `item add` or `item change` would leave a projected item without a field its level
  requires, or with a Plan the status rule reports
- **THEN** it is refused naming the defect and no line is written

#### Scenario: Changing a field or level

- **WHEN** `item change` gives a different level or a different value for a stored field
- **THEN** the next version holds the change and the earlier version stays

#### Scenario: Changing the reading

- **WHEN** `item read` gives a non-empty text different from the latest reading version
- **THEN** the next reading version is appended and the item record is not changed

#### Scenario: A reading unchanged

- **WHEN** `item read` gives the text of the latest reading version
- **THEN** it is refused as unchanged and no version is appended

#### Scenario: Changing the state

- **WHEN** `item state` gives a state the conventions know other than `withdrawn`, and a different
  state from the current one
- **THEN** the next item version holds the new state

#### Scenario: Withdrawing an item

- **WHEN** `item withdraw` names an item not already withdrawn
- **THEN** the next item version holds state `withdrawn` with action `withdraw`

#### Scenario: Splitting an item

- **WHEN** `item split` names an item not withdrawn or replaced and two or more new identifiers
- **THEN** one append writes version 1 of each new item with the old item's level, state and
  fields except `Reading`, and the old item's next version with state `replaced`, all with action
  `split`

#### Scenario: Listing items

- **WHEN** `item list --record NAME` runs
- **THEN** it prints one line per item in ledger order with its identifier, level, state and
  applicability

#### Scenario: The writer of an item change

- **WHEN** an item command has both `--agent` and `--session`, neither, or only one
- **THEN** it records `{"agent", "session"}, records `{"person": true}`, or is refused

#### Scenario: Referring to an item that does not exist

- **WHEN** `item change`, `read`, `state`, `withdraw` or `split` names an identifier no version
  holds
- **THEN** it is refused naming the identifier and no line is written

### Requirement: The body is generated from the items ledger

The body SHALL be a generated view of the items ledger and the readings ledger: a header comment
naming the item commands, then each item in creation order as a record format 4 heading and its
fields, `Reading` from the latest reading version. After every write the body is replaced
atomically and the declared hash updated. The text SHALL parse back to the same items.

#### Scenario: A command that writes an item

- **WHEN** an item command appends a version
- **THEN** the body holds the generated text for the ledger's current versions and its hash
  matches the declared hash

#### Scenario: An item with a reading

- **WHEN** the latest reading version of a projected item holds a text
- **THEN** the generated body writes it as the item's `Reading` field

#### Scenario: A record with no items

- **WHEN** the ledger holds no items
- **THEN** the generated body is the header alone

### Requirement: A hand edit to the body stops the next command

Before an item command appends, it SHALL compare the body with the text the ledger generates. When
they differ the command SHALL stop, report the first differing lines, append no ledger entry and
leave the body as it is.

#### Scenario: The body edited outside the product

- **WHEN** a line of the body is changed by hand and the person runs an item command
- **THEN** the command stops naming the changed line, the ledger is unchanged and the body keeps
  the hand edit

#### Scenario: The body missing

- **WHEN** the body file is gone and an item command runs
- **THEN** the command stops naming the body as missing and writes nothing

### Requirement: `record render` rewrites the body from the ledger

`symphron record render --record NAME` SHALL write the generated body again from the items ledger
and the latest readings, replacing any hand edit, and update the declared hash.

#### Scenario: A body edited by hand

- **WHEN** `record render` runs on a record whose body differs from the rendered ledger text
- **THEN** the body equals the rendered text and its hash matches the declared hash

### Requirement: An existing record imports its body once

`symphron record import --record NAME` SHALL import the body of a declared, in-force record: save
its original bytes read-only as `body.before-items.md`, append version 1 of each item and each
reading, write the generated body and update the declared hash. It SHALL refuse an existing
ledger, saved original, or unreadable body, writing nothing.

#### Scenario: A record with a Markdown body

- **WHEN** `record import` runs on a record whose body holds items
- **THEN** the items ledger holds version 1 of each item, the readings ledger holds their
  readings, `body.before-items.md` holds the original bytes read-only, and the body is the
  generated text

#### Scenario: A record already imported

- **WHEN** `record import` runs on a record whose items ledger exists
- **THEN** it is refused and neither ledger nor body changes

#### Scenario: A body the grammar refuses

- **WHEN** the body has a heading or field the grammar does not know
- **THEN** the import is refused naming the line and nothing is written

#### Scenario: A failure after the first append

- **WHEN** the import fails after its first append
- **THEN** the body is put back in step with the ledger before the error is raised

#### Scenario: A record not imported

- **WHEN** `record status` or the projection runs on a record without an items ledger
- **THEN** the status reports the missing ledger naming `record import`, and the projection fails
  naming it

### Requirement: Readings are kept as versions and written by item commands

The readings ledger SHALL keep each version of a reading once, numbered under the ledger's lock,
and the latest version whose entry is an item identifier SHALL be that item's current reading.
Reading versions SHALL be written by `item add`, `item read` and `record import`; the projection
SHALL NOT store a reading version.

#### Scenario: A reading written by a command

- **WHEN** `item add --reading` or `item read` gives a text different from the latest version
- **THEN** the next version of that entry is stored with the command's UTC time

#### Scenario: A reading unchanged

- **WHEN** the import reads a reading whose text equals the latest stored version
- **THEN** no new version is stored

#### Scenario: A projection

- **WHEN** the projection runs over an item whose reading version is stored
- **THEN** it shows that reading and writes nothing to the readings ledger

### Requirement: The projection reads items from the ledger

The projection SHALL build its items from the items ledger and each item's latest reading
version, and SHALL NOT read or write the body file. The same marks, budget and order of giving up SHALL apply.

#### Scenario: The body deleted

- **WHEN** the projection runs on a record whose items ledger and readings ledger are readable and
  whose body file is missing
- **THEN** the projection is made from the ledger and the record is delivered

#### Scenario: An item changed by a command

- **WHEN** an item's state, level or words change by an item command and the projection runs
- **THEN** the projection reflects the ledger's latest version

### Requirement: An unmarked restatement binds by its text

An unmarked restatement SHALL bind by its text to the one entry whose latest reading version written before the restatement has that text, compared with whitespace runs collapsed. A text that fits two or more entries SHALL bind none and be reported as unresolved with those entries.

#### Scenario: An unmarked restatement whose text is one entry's latest reading

- **WHEN** a restatement carries no marker and its body, after the restatement phrase and its colon, equals with whitespace collapsed the text of one entry's latest reading version written before the restatement
- **THEN** the restatement binds to that version, and the version's state is awaiting an answer

#### Scenario: An unmarked restatement whose text fits two entries

- **WHEN** an unmarked restatement's body equals the text of the latest reading version of two or more entries written before the restatement
- **THEN** it binds to none of them, and the computation reports it as unresolved naming those entries

#### Scenario: An unmarked restatement that is no stored reading

- **WHEN** an unmarked restatement's body matches no entry's latest reading version written before the restatement
- **THEN** it binds to nothing and is not reported as unresolved

#### Scenario: An unmarked restatement of an older version's text

- **WHEN** an unmarked restatement's body equals an older version's text but not the entry's latest version written before the restatement
- **THEN** it binds to nothing

#### Scenario: A version written after the restatement

- **WHEN** the only matching reading version was written after the restatement
- **THEN** the restatement binds to nothing

#### Scenario: A marked restatement

- **WHEN** a restatement carries a marker naming an entry and a version, and its text holds that version's text
- **THEN** it binds to the version the marker names

#### Scenario: A restatement with only one marker field

- **WHEN** a restatement row carries an entry without a version, or a version without an entry
- **THEN** it is marked, binds to nothing, and is not bound by its text

#### Scenario: A typed confirmation right after one unmarked restatement

- **WHEN** the person's own message, the first after an assistant record that restated exactly one version without a marker, is a confirming answer
- **THEN** the version the restatement bound by its text is confirmed by typing, with the message as evidence

#### Scenario: A typed confirmation after restatements that bound more than one version

- **WHEN** the confirming message follows a record whose restatements bound more than one version
- **THEN** no version is confirmed by it

### Requirement: Unresolved restatements are reported in the record's state

`symphron record status` SHALL report each unresolved restatement with its message id, its text and the entries it fits, and SHALL report a fault in its place when the agreement state cannot be computed.

#### Scenario: Unresolved restatements

- **WHEN** an unmarked restatement's text fits the latest reading of two or more entries
- **THEN** the report lists it as unresolved with its message id, its text and those entries, and counts it; when there are none it says so

#### Scenario: An agreement state that cannot be computed

- **WHEN** a ledger the agreement state reads is damaged or holds an entry the computation cannot read
- **THEN** the report states that fault in place of the unresolved restatements and still reports the rest of the record

### Requirement: An item states where it applies

An item version MAY state `applies`, a non-empty list of path patterns naming directories or
files; an item version without it applies everywhere. A relative pattern SHALL resolve against
the record's repository root (the nearest ancestor of the body holding `.git`, else the body's
directory); an absolute pattern SHALL stand as written. A pattern SHALL be normalized before it is
stored or compared: `.` and `..` resolved, trailing slash dropped, symbolic links and letter case
resolved.

#### Scenario: An item added with patterns

- **WHEN** `item add` is given `--applies src --applies docs`
- **THEN** the item's version states `applies` as `src` and `docs`, and the generated body shows `- Applies to: src, docs`

#### Scenario: Patterns are normalized

- **WHEN** a pattern is given as `./src/` or as a path holding `..`
- **THEN** the stored pattern has `.` and `..` resolved and no trailing slash

#### Scenario: A relative pattern

- **WHEN** an item states a relative pattern and the record's body lies inside a repository
- **THEN** the pattern resolves against that repository's root

#### Scenario: A malformed applicability in the ledger

- **WHEN** an item entry states `applies` as something other than a non-empty list of valid patterns
- **THEN** loading the items ledger stops with an item fault naming the item

### Requirement: The item commands write where an item applies

`symphron item add` and `item change` SHALL accept `--applies PATTERN` repeated, setting or
replacing the list, and `--everywhere`, clearing it; giving both or no change SHALL be refused. A
pattern that is empty, holds a comma or a line break, or starts with `~` SHALL be refused without
writing. The generated body SHALL show `- Applies to: PATTERN, PATTERN`; split children SHALL
inherit it; import SHALL read that line back into `applies`.

#### Scenario: A pattern the ledger refuses

- **WHEN** a pattern is empty, holds a comma or a line break, or starts with `~`
- **THEN** the command refuses naming the pattern, and writes nothing

#### Scenario: Applicability given as a field

- **WHEN** `item add` or `item change` is given `--field Applies to=src`
- **THEN** the command refuses and names `--applies`

#### Scenario: Changing and clearing applicability

- **WHEN** `item change` is given `--applies docs`, and later `--everywhere`
- **THEN** the first version states only `docs`, the second has no `applies`, and each is a new version

#### Scenario: Both flags together

- **WHEN** `item change` is given both `--applies src` and `--everywhere`
- **THEN** the command refuses and writes nothing

#### Scenario: Another field changes

- **WHEN** `item change` changes the level of an item that states `applies`
- **THEN** the new version keeps the same `applies`

#### Scenario: A split item

- **WHEN** an item that states `applies` is split
- **THEN** each child version states the same `applies`

#### Scenario: Importing a body

- **WHEN** a body whose item shows `- Applies to: src, docs` is imported
- **THEN** the imported item version states `applies` as `src` and `docs` and its fields hold no `Applies to`

### Requirement: The item list command lists where each item applies

`symphron item list --record NAME` SHALL print one line per item in ledger order, giving its id,
level, state and applicability: `everywhere`, or the patterns joined by `, `.

#### Scenario: Items with and without applicability

- **WHEN** `item list` runs on a record whose items include one that states `applies` and one that does not
- **THEN** the first line names the patterns and the second says `everywhere`

### Requirement: The projection selects items by their applicability

The projection SHALL include only the items in force that apply everywhere, whose pattern covers
the session's directory, or whose pattern meets a path named in the prompt. A pattern covers a
path when they are equal or the path lies under the pattern's directory, and meets a prompt path
when either covers the other. Selection SHALL depend only on applicability, directory and prompt;
with neither a directory nor a prompt, every item SHALL be selected.

#### Scenario: An item that applies everywhere

- **WHEN** a projection is made for any directory and prompt
- **THEN** an item without `applies` is shown

#### Scenario: A pattern covering the session's directory

- **WHEN** an item states `applies` as `src` and the session's directory lies under the record's repository root joined with `src`
- **THEN** the item is shown

#### Scenario: A pattern not covering the session's directory

- **WHEN** an item states `applies` as `src` and the session's directory lies under `docs`
- **THEN** the item is not shown, and the header names one item not selected with `symphron item list --record NAME`

#### Scenario: A path named in the prompt

- **WHEN** the prompt names `src/app.py`, or `` `src/app.py`. ``, and an item states `applies` as `src/app.py` or as `src`
- **THEN** the item is shown

#### Scenario: A prompt naming a directory

- **WHEN** the prompt names `./src` and an item states `applies` as `src/app.py`
- **THEN** the item is shown

#### Scenario: No directory and no prompt

- **WHEN** a projection is made with neither a session directory nor a prompt text
- **THEN** every item in force is selected and no not-selected line appears

### Requirement: A prompt path is read from the prompt's tokens

Paths named in the prompt SHALL be the whitespace- or punctuation-delimited tokens that hold `/`
and no `://`, with surrounding punctuation dropped. A token SHALL lose a trailing line number and
column number, each written as a colon and digits, before it is resolved as a path. A relative path
SHALL resolve against the session's directory; a token without `/` SHALL NOT be taken as a path,
and neither SHALL a token resolving to the filesystem root or to a directory above the session's
own.

#### Scenario: A token that is not a path

- **WHEN** the prompt holds a bare file name with no `/`
- **THEN** it is not taken as a path named in the prompt

#### Scenario: A lone slash

- **WHEN** the prompt holds `/` as a token
- **THEN** it is not taken as a path named in the prompt

#### Scenario: A directory above the session's own

- **WHEN** a session works in one project and the prompt names the directory that holds all projects
- **THEN** the items of the other projects are not selected

#### Scenario: A relative path in the prompt

- **WHEN** the prompt names `../docs/a.md` and the session's directory is the repository root joined with `src`
- **THEN** it is resolved to the repository root joined with `docs/a.md` before it is matched

#### Scenario: Punctuation around a path

- **WHEN** the prompt names a path inside backticks or bold, or followed by a comma or a full stop
- **THEN** the punctuation is dropped and the path itself is matched

#### Scenario: A path with a line number

- **WHEN** the prompt names `src/app.py:42` or `src/app.py:42:7`, and an item states `applies` as
  `src/app.py` or as `src`
- **THEN** the item is shown, as it is when the prompt names `src/app.py`

### Requirement: The projection names the items it did not select

Items not selected SHALL NOT be shown. When any item is not selected, the projection SHALL state
their count on one line of its header naming `symphron item list --record NAME`, and the budget
rules SHALL apply to the selected items only.

#### Scenario: The not-selected line

- **WHEN** two items in force are not selected
- **THEN** the header states `2` items not selected and names `symphron item list --record NAME`

#### Scenario: The budget applies to the selected items

- **WHEN** the items not selected would have pushed the projection over its budget
- **THEN** only the selected items count against the budget, and nothing is shortened or cut for the unselected ones

### Requirement: The generated body writes an item's fields in a fixed order

The generated body SHALL write an item's fields as `Words`, `Reading`, `Relations`, `Applies to`,
then the other labels in label order, whatever order the entry's fields are held in. The body a
write produces SHALL equal the text generated from the ledger read back.

#### Scenario: Fields held out of label order

- **WHEN** an item's fields are held in an order other than label order
- **THEN** the generated body writes `Words`, `Reading`, `Relations`, `Applies to`, then the other
  labels in label order

#### Scenario: Importing a body whose fields are out of label order

- **WHEN** `record import` imports a body whose item lists `Context`, `History`, `Carrier` and
  `Plan` in that order
- **THEN** the written body equals the text generated from the items ledger read back, and
  `record status` reports no changed body

#### Scenario: A field added before an existing label

- **WHEN** `item change` adds a field label that sorts before an existing label
- **THEN** the written body equals the text generated from the items ledger read back

### Requirement: `record render` keeps the body it replaces

When the body differs from the generated text, `symphron record render` SHALL first keep its bytes
beside the ledgers as `body.replaced-<first 12 digits of their SHA-256>.md` and SHALL print that
path, also when a later step fails.

#### Scenario: A hand edit is kept

- **WHEN** `record render` runs on a record whose body differs from the rendered ledger text
- **THEN** the printed file beside the ledgers holds the replaced bytes

#### Scenario: Nothing to keep

- **WHEN** `record render` runs on a record whose body is missing or equals the rendered ledger text
- **THEN** the body equals the rendered text and no file is kept

#### Scenario: The body cannot be kept

- **WHEN** `record render` runs on a body that cannot be read, or on an edited one whose copy beside
  the ledgers cannot be written
- **THEN** the command refuses and the body is unchanged

#### Scenario: A failure after the body is kept

- **WHEN** `record render` has kept an edited body and the declared hash cannot be written
- **THEN** the refusal prints the kept file's path

### Requirement: The projection says how an item is changed

The projection's header SHALL state that items are changed only with `symphron item`.

#### Scenario: Any projection

- **WHEN** a record is projected
- **THEN** its header names `symphron item` as the only way to change an item

### Requirement: The projection gives up decisions before open work

Over its budget the projection SHALL shorten and cut decisions first, then goals, then tasks, then
constraints, and within a level the older item before the newer. A question SHALL never be cut.

#### Scenario: Decisions and tasks over the budget

- **WHEN** a record of decisions and open tasks exceeds the budget by less than its decisions hold
- **THEN** every task is shown, and decisions are cut

#### Scenario: Two decisions of which one fits

- **WHEN** the budget leaves room for one of two decisions
- **THEN** the later one is shown

### Requirement: The projection says only what an agent can use

The projection SHALL not show notes on when or where words were said, nor a relation to an item that it
does not show. A goal that an item serves and an item that limits it SHALL be named on its line when they
are shown. The header SHALL say that the order of the lines is not the order in time.

#### Scenario: A limit that is not shown

- **WHEN** an item is limited by one item that the projection shows and one that it does not
- **THEN** its line names the first and not the second

#### Scenario: A goal that is shown

- **WHEN** a task serves a goal that the projection shows
- **THEN** the task's line names the goal

### Requirement: One item can be printed whole

`symphron item show --record NAME --id ID` SHALL print the item as the generated body writes it, then the
state of its reading, when each of its words was said as the stored messages state it, and the words
that were not found among them. It SHALL refuse an id that the record does not hold.

#### Scenario: An item in the record

- **WHEN** `item show` names an item of the record
- **THEN** it prints the item's heading and every field, uncut, and with `--json` the same text

#### Scenario: A reading that no longer stands

- **WHEN** `item show` names an item whose latest reading was corrected
- **THEN** the reading is printed, and the line after the item says that it was corrected

#### Scenario: Words that stand in several messages

- **WHEN** a quote of the item is found in more than one stored message
- **THEN** their number and the times of the first and the last are printed

#### Scenario: A ledger that cannot be judged

- **WHEN** the agreement ledgers hold an entry that cannot be read safely
- **THEN** the item is printed all the same, and the line after it says why its standing cannot be told

#### Scenario: An unknown item

- **WHEN** `item show` names an id that the record does not hold
- **THEN** it refuses and names the id

### Requirement: A record may name chats

A record MAY declare `chats`, a list of `<source>:<chat id>` as Hermes's store states them. A named chat
SHALL be served besides what the record's scope, sessions and conversations serve, and SHALL not narrow
them. Two records in force SHALL not name one chat.

#### Scenario: A record with a scope and chats

- **WHEN** a record declares a scope and a chat
- **THEN** sessions inside the scope are served as before, and the chat is served too

#### Scenario: A chat that two records name

- **WHEN** two records in force name the same chat
- **THEN** the configuration is refused, naming both records and the chat

#### Scenario: A value of another shape

- **WHEN** `chats` is not a list, or an entry has no source, a source that the criteria do not list or no
  chat id
- **THEN** the configuration is refused, naming the record

### Requirement: The record that names a session serves it

When two records in force would serve one session and one of them alone names it, by its session id or its
conversation id, that one SHALL serve it. Two that both name it SHALL be a fault.

#### Scenario: A session named by one record inside the scope of another

- **WHEN** a record without a scope names the session, and the session works inside another record's scope
- **THEN** the naming record is projected there and stores what is said, and the other does neither

#### Scenario: The naming record has ended

- **WHEN** the record that names the session is past its end date
- **THEN** the record whose scope holds the directory serves the session

#### Scenario: A session id and a conversation id

- **WHEN** one record names the session's id and another the conversation's
- **THEN** the hook tells the fault, naming both records, and serves neither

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
