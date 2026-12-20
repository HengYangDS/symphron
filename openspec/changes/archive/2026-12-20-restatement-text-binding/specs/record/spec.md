## ADDED Requirements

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

## MODIFIED Requirements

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
- **THEN** reading stops with an error, so that nothing is logged twice

#### Scenario: Questions that are not text

- **WHEN** a control call carries its questions in a shape other than a list of objects, or a question that is not text
- **THEN** reading stops with an error

#### Scenario: A block type the criteria do not know

- **WHEN** an agent's record holds a content block of a type the criteria do not list
- **THEN** reading stops with an error naming that type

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
