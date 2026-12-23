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

- **WHEN** an agent's record appears twice under the same identifier and time with the same content
- **THEN** what it showed is logged once and the repeat is counted

#### Scenario: One record with two contents

- **WHEN** an agent's record appears twice under the same identifier and time with different content
- **THEN** reading stops with an error

#### Scenario: Questions that are not text

- **WHEN** a control call carries its questions in a shape other than a list of objects, or a question that is not text
- **THEN** reading stops with an error

#### Scenario: A block type the criteria do not know

- **WHEN** an agent's record holds a content block of a type the criteria do not list
- **THEN** reading stops with an error naming that type
