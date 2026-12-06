## Purpose

Reads a coding agent's session record and returns each message with the evidence of its
origin, so that a person's own words can be told apart from what an agent generated or
another session relayed.

## ADDED Requirements

### Requirement: A Hermes message is returned as origin pending with its session source

The extraction SHALL return each user message of a Hermes session store verbatim as origin pending, naming the source of its session as a clue, and SHALL never return one as the person's own words.

#### Scenario: A message of an interactive session

- **WHEN** a user message belongs to a session whose source the criteria list
- **THEN** it is returned as origin pending, with its text as stored for display and the session source in its evidence

#### Scenario: The copy sent to the model carries more text

- **WHEN** a user message has a model-side copy that differs from the text stored for display
- **THEN** the text stored for display is returned

#### Scenario: A message with structured content

- **WHEN** a user message is stored as structured parts
- **THEN** the text of its text parts is returned in order and the other parts are dropped

#### Scenario: A message archived by a compaction

- **WHEN** a user message is no longer in the live context because a compaction archived it
- **THEN** it is returned like any other message

#### Scenario: A message stored more than once

- **WHEN** several rows of one session share a message identifier
- **THEN** one message is returned for them, with the text of the latest copy that is live or archived

#### Scenario: A message the person took back

- **WHEN** no copy of a user message is live or archived by a compaction
- **THEN** it is returned once as origin pending and its evidence says it was taken back

#### Scenario: A row of another role

- **WHEN** a row's role is one the criteria list as not the user's
- **THEN** it is not returned and is not counted as a message left out

### Requirement: Rows the Hermes client produced are left out

The extraction SHALL leave out, and count, every user-role row the client produced itself, and every row of a delegate child session.

#### Scenario: A compaction summary

- **WHEN** a user-role row is marked as a compaction summary
- **THEN** it is not returned and is counted as left out

#### Scenario: A generated display kind

- **WHEN** a user-role row carries a display kind the criteria list as generated
- **THEN** it is not returned and is counted as left out

#### Scenario: A row the gateway only observed

- **WHEN** a user-role row is marked as observed and not as a prompt
- **THEN** it is not returned and is counted as left out

#### Scenario: A delegate child session

- **WHEN** a session is marked as delegated from another session
- **THEN** none of its messages is returned and each is counted as left out

### Requirement: A reply to the question control is a control reply with its question

The extraction SHALL return each answered response in a `clarify` tool row as a control reply carrying its question and its answer, and SHALL count each skipped or unanswered response as left out.

#### Scenario: An answered question

- **WHEN** a `clarify` tool row holds a response whose status is answered
- **THEN** the answer is returned as a control reply with its question and with the tool row as its place

#### Scenario: A multi-select answer

- **WHEN** an answered response holds several items
- **THEN** its items are returned in order, joined by `"; "`

#### Scenario: A question that was not answered

- **WHEN** a response is skipped or left unanswered
- **THEN** no message is returned for it and it is counted as left out

#### Scenario: A control row that holds no responses

- **WHEN** a control row holds no responses and states an outcome the criteria list
- **THEN** no message and no count comes from it

#### Scenario: An outcome the criteria do not know

- **WHEN** a control row states an outcome the criteria do not list
- **THEN** extraction stops with an error naming that outcome

#### Scenario: A status the criteria do not know

- **WHEN** a response states a status the criteria do not list
- **THEN** extraction stops with an error naming that status

#### Scenario: A control row the client marked itself

- **WHEN** a control row carries a mark the criteria list as the client's own
- **THEN** it is not returned and is counted as left out under that mark

### Requirement: A mid-turn steer is returned as the person's text

The extraction SHALL return a user row whose display kind marks a mid-turn steer with the client's wrapper removed, and SHALL stop when such a row holds the wrapper in another form.

#### Scenario: A steer

- **WHEN** a user row is marked as a steer and holds the client's out-of-band wrapper around its text
- **THEN** its text without the wrapper is returned as origin pending and its evidence says it was a mid-turn steer

#### Scenario: A steer in another form

- **WHEN** a user row marked as a steer does not hold the wrapper exactly
- **THEN** extraction stops with an error naming the row

#### Scenario: A copy of a steer that lost its marker

- **WHEN** a message the store marks as a steer also has a copy whose row does not carry that display kind
- **THEN** the message is returned once, as a mid-turn steer, with the wrapper removed

### Requirement: A message copied into a branch session is returned once

The extraction SHALL return a message whose identifier appears in a branch session once, in the session where it was first said, and SHALL count the copies it leaves out.

#### Scenario: A branch copy

- **WHEN** a branch child session holds a copy of a parent message under the same message identifier
- **THEN** one message is returned in the parent session and the copy is counted as left out

#### Scenario: The same identifier in unrelated sessions

- **WHEN** two sessions that are not in one branch lineage hold the same message identifier
- **THEN** each is returned as its own message, as before

### Requirement: Unknown structure in a Hermes store stops the run

The extraction SHALL stop with an error when a session store states something the criteria do not know.

#### Scenario: A session source the criteria do not know

- **WHEN** a user message belongs to a session whose source is not in the criteria
- **THEN** extraction stops with an error naming that source

#### Scenario: A display kind the criteria do not know

- **WHEN** a user-role row carries a display kind that is not in the criteria
- **THEN** extraction stops with an error naming that kind

#### Scenario: A store without the expected columns

- **WHEN** the store lacks a column the extraction reads
- **THEN** extraction stops with an error naming the column
