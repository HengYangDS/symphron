# extraction Specification

## Purpose

Reads a coding agent's session record and returns each message with the evidence of its
origin, so that a person's own words can be told apart from what an agent generated or
another session relayed.

## Requirements

### Requirement: No Codex message is recorded as the person's own words

The extraction SHALL return every user message of a Codex session log as origin pending, in the order the client handed them to the model, because no record of the log shows who sent a message. The evidence SHALL name the trigger the client declared for the message's turn, as declared by the client, and the source of its thread.

#### Scenario: A turn the input box started

- **WHEN** a message belongs to a turn whose declared trigger is the input box
- **THEN** it is returned as origin pending, with that trigger and the thread source named

#### Scenario: No trigger

- **WHEN** a message belongs to a turn that states no trigger
- **THEN** it is returned as origin pending, and the evidence says no trigger was stated

#### Scenario: A later message of a turn

- **WHEN** a turn holds more than one message
- **THEN** the evidence of each message after the first says it is not the first of its turn

#### Scenario: A turn that starts twice

- **WHEN** two start records of one turn declare different triggers
- **THEN** extraction stops with an error naming that turn

#### Scenario: Turns that interleave

- **WHEN** a message of one turn is handed to the model between two messages of another
- **THEN** the three are returned in the order they were handed to the model

### Requirement: A Codex thread is identified by the first header of its log

The extraction SHALL take the thread and its source from the first session header of a log, SHALL name the source in the evidence whatever kind of thread it is, and SHALL stop on a source the criteria do not know, on a header without a thread id and on a record that comes before the header.

#### Scenario: A sub-agent's or an internal thread

- **WHEN** the first header states a tagged source the criteria list
- **THEN** the thread's messages are returned as origin pending with that source named

#### Scenario: A thread source the criteria do not know

- **WHEN** a session log states a plain or tagged thread source that is not in the criteria
- **THEN** extraction stops with an error naming that source

#### Scenario: A record before the header

- **WHEN** a turn start, a user message or a completed user message comes before the first session header
- **THEN** extraction stops with an error

### Requirement: A forked thread's log is read as its own thread

The extraction SHALL treat a log whose first header names a fork parent as a fork, SHALL leave out and count a user message whose record is marked as copied, and SHALL say on each message it returns from such a log that the log is a forked thread's and the record is not marked as copied.

#### Scenario: A fork

- **WHEN** a log's first header names a parent, its second header is that parent, and it holds a copied message and a new one
- **THEN** only the new message is returned, its evidence says the log is a forked thread's and the record is not marked as copied, and the copy is counted as left out

#### Scenario: A fork without the parent's header

- **WHEN** a log's first header names a parent and the log holds a copied message and a new one, with no second header
- **THEN** only the new message is returned, with the same statement in its evidence

### Requirement: A record whose thread cannot be told stops the run

The extraction SHALL accept one second session header only when it is the parent the first header names, and SHALL stop on any other second header, on a record marked as copied in a log that names no parent, and on a message that is not marked and sits before a copied record.

#### Scenario: A second header that is not the parent

- **WHEN** a log holds a second session header that the first header does not name as its fork parent
- **THEN** extraction stops with an error

#### Scenario: An unmarked message among copied history

- **WHEN** a message that is not marked as copied comes before a record that is
- **THEN** extraction stops with an error naming that message

#### Scenario: A copy in a log that names no parent

- **WHEN** a record is marked as copied and the log's first header names no fork parent
- **THEN** extraction stops with an error

### Requirement: A Codex user message is read from two records that agree

The extraction SHALL take a user message from the message the client handed to the model, giving
it that record's id and time whether or not a completed item reports it. A completed item of its
turn with the same text SHALL match a message marked as the user's text; one that matches none,
names another thread or none, sits in another envelope, is copied or repeats an id SHALL stop the
run, except that a continued read keeps an unmatched item for a later message.

#### Scenario: A message with no completed item

- **WHEN** a message marked as the user's text has no completed item in its turn
- **THEN** it is returned as origin pending, and its evidence says no completed item was recorded

#### Scenario: The id and time of a message a completed item reports

- **WHEN** a message marked as the user's text has a completed item of its turn with the same text
- **THEN** the returned message carries its own message record's id and time, and the completed
  item confirms its text

#### Scenario: The id and time of a message no completed item reports

- **WHEN** a message marked as the user's text has no completed item
- **THEN** the returned message carries its own record's id and time

#### Scenario: A turn cut short after its first message

- **WHEN** a turn holds two messages and a completed item for the first only
- **THEN** both are returned, and the evidence of the second says no completed item was recorded

#### Scenario: Texts that differ

- **WHEN** a completed user message carries a text other than the one handed to the model
- **THEN** extraction stops with an error naming the completed message

#### Scenario: A completed message of another thread

- **WHEN** a completed user message names a thread other than the log's, or names none
- **THEN** extraction stops with an error naming the completed message

#### Scenario: Two messages that would share an id

- **WHEN** a message with no completed item and a completed message of another turn carry the same id
- **THEN** extraction stops with an error naming that id

#### Scenario: A turn whose messages and completed items are not in the same order

- **WHEN** a turn's messages and its completed items hold the same texts in a different order
- **THEN** each message is paired with the completed item of the same text

#### Scenario: A completed item that arrives before its message in a continued read

- **WHEN** a continued read holds a completed user message whose turn has no message waiting for it
- **THEN** the item waits in the place without its text, and a later read holding the message
  returns it with the message record's id and time, the item confirming its text

#### Scenario: A carried item that matches no waiting message

- **WHEN** a completed item arrives in a continued read while a message of its turn waits for its own item, and the item's text differs from that message's
- **THEN** extraction stops with an error naming the completed item

### Requirement: The kind of a Codex user-role message decides whether it is a message

The extraction SHALL return a user-role message whose stated content kinds are exactly one kind the criteria list as the user's, SHALL leave out and count one whose kinds are all listed as injected, and SHALL stop on any other statement of kinds, on a message without an id of its own, on one that names no turn or another thread, and on one whose content is not a list of parts.

#### Scenario: The goal set for a thread

- **WHEN** a user-role message states the kind of a thread's goal
- **THEN** it is returned as origin pending, as stored, with that kind named in the evidence

#### Scenario: Content the client injected

- **WHEN** every kind a user-role message states is listed as injected
- **THEN** it is not returned and is counted as left out

#### Scenario: The prompt of a scheduled run

- **WHEN** a user-role message states only the kind of the prompt the client supplies when an automation starts a turn
- **THEN** it is not returned and is counted as left out, and the messages the person sent in the same session are read

#### Scenario: A kind the criteria do not know

- **WHEN** a user-role message states an unknown kind, a mix of the user's kind with another, or no kind
- **THEN** extraction stops with an error

#### Scenario: A message with no text

- **WHEN** a message of the user's kind holds no text, with or without a completed item that holds none either
- **THEN** it is not returned and is counted as left out

#### Scenario: A message that names another thread

- **WHEN** a user-role message, of the user's kind or injected, names a thread other than the log's
- **THEN** extraction stops with an error naming that message

#### Scenario: Content that is not text

- **WHEN** a message holds text and a part that is not text or not an object
- **THEN** the text is returned and the evidence says how many parts are not text

### Requirement: A reply given through Codex's question control is a control reply

The extraction SHALL return a message of the user's text that starts with the client's
question-control wrapper's opening tag and whose whole text is the wrapper as one control reply
per question answered, each with its asking tool, question and answer. A text that starts with
the opening tag and is no complete wrapper SHALL stop the run; a text holding the tag inside other
text SHALL be returned as the person's text. The turn's trigger is a clue only, not what makes a
message a reply.

#### Scenario: Two questions answered in one message

- **WHEN** a message of the user's text answers two questions through the question control
- **THEN** it is returned as two control replies, in the order the client wrote them, each with its question and its answer

#### Scenario: A typed message in the turn a reply came in

- **WHEN** a turn the question control started also carries a message the person typed
- **THEN** the typed message is returned as origin pending

#### Scenario: A reply with no completed item

- **WHEN** a question-control reply has no completed item in its turn
- **THEN** each reply carries the message's own record id and time

#### Scenario: Every answer blank

- **WHEN** every answer in the wrapper is blank
- **THEN** the message is not returned and is counted as left out

#### Scenario: The wrapper in another form

- **WHEN** a message's text starts with the wrapper's opening tag and lacks its closing tag, holds
  no JSON array after the tag, or holds an item that is not a call, a question and an answer
- **THEN** extraction stops with an error

#### Scenario: A message that mentions the wrapper tag

- **WHEN** a message's text holds the wrapper's opening tag or a complete wrapper inside other
  text, not at its start
- **THEN** it is returned as the person's text, not as a reply

### Requirement: An extraction counts what it leaves out, by reason

Every extraction SHALL count each user-role record it does not return under the reason it was left out, including a record that holds nothing the person typed, a tool result, answers whose question is not in the record, and a further stored copy of a message already returned.

#### Scenario: Records left out for different reasons

- **WHEN** a session record holds records left out for different reasons
- **THEN** the result gives a count for each reason, and their sum is the number of records left out

#### Scenario: A record with nothing the person typed

- **WHEN** a Claude Code user record holds only a block the client added or only a picture
- **THEN** it is not returned and is counted under that reason

#### Scenario: Stored copies of one message

- **WHEN** a Hermes store holds three rows of one message
- **THEN** the message is returned once and two rows are counted as further copies

#### Scenario: A form returned with no answer

- **WHEN** a Claude Code record answers a known form with no answer, or with empty ones only
- **THEN** it is not returned and is counted under that reason

#### Scenario: A message with no text in a Hermes store

- **WHEN** a Hermes user row holds no text, or structured content with no text part
- **THEN** it is not returned and is counted as holding no text

### Requirement: Every user-role record is returned, counted or stops the run

For every agent, the extraction SHALL do exactly one of three things with a user-role record: return it, count it as left out under a reason, or stop the run with the unknown-format error. A record whose shape the extraction does not expect, and a message that lacks an id, a session or a time, SHALL stop the run. A line that is not a record SHALL be counted as unreadable.

#### Scenario: Mutated records

- **WHEN** one value, key, record or the order of two records of a valid session record is changed at random, many times from a fixed seed
- **THEN** each run either stops with the unknown-format error or returns and counts, between them, exactly as many user-role records as the input holds (the answers of one form counting as one record), returns no message twice, and returns every message under the session or thread its record names

#### Scenario: A line that is not a record

- **WHEN** a line of a session file is valid JSON and not an object
- **THEN** it is counted as unreadable and the rest is read

#### Scenario: Typed text beside a tool result

- **WHEN** a Claude Code user record holds a tool result and typed text
- **THEN** extraction stops with an error naming the record

#### Scenario: A row whose session is missing

- **WHEN** a Hermes user row names a session that is not in the store
- **THEN** extraction stops with an error naming that session

#### Scenario: Structured content that cannot be read

- **WHEN** a Hermes user row holds structured content that is not a list of parts, or is nested too deep to parse
- **THEN** extraction stops with an error naming the message

#### Scenario: A message that repeats a copied one

- **WHEN** a Codex message that is not marked as copied carries the id of a record that is
- **THEN** extraction stops with an error naming that id

#### Scenario: A completed message with a part that is not an object

- **WHEN** a completed Codex user message holds a content part that is not an object
- **THEN** extraction stops with an error naming the completed message

### Requirement: A session file is read one record per line feed

The extraction SHALL split a session file at line feeds only, SHALL read each line as UTF-8, and SHALL count as unreadable a line that is not UTF-8, not JSON, nested too deep to parse, or not an object.

#### Scenario: A line separator inside a record

- **WHEN** the text of a record holds a Unicode line or paragraph separator
- **THEN** the record is read whole and no line is counted as unreadable

#### Scenario: A line that cannot be decoded or parsed

- **WHEN** a session file holds a line that is not UTF-8, a line in another Unicode encoding and a line nested too deep to parse
- **THEN** each is counted as unreadable and the rest is read

### Requirement: No message is returned twice

The extraction SHALL identify a returned message by its session, its record id, its time and, for an answer of a form, its question, and SHALL stop when two returned messages would share that identity. The answers of one form SHALL be returned as one reply each, citing the one record that holds them; a blank answer SHALL be left out, and a reply whose every answer is blank SHALL be counted as left out.

#### Scenario: A form with two answers

- **WHEN** a Claude Code record answers two questions of a known form
- **THEN** two control replies are returned, each with its question, both citing that record, and nothing is counted as left out

#### Scenario: A form answer of text with its own spacing

- **WHEN** a Claude Code record answers a known form with text that begins or ends with spaces
- **THEN** the control reply holds that answer as typed

#### Scenario: A form answer that is not a string

- **WHEN** a Claude Code record answers a known form with `null`, an object, or a list that holds anything but text
- **THEN** extraction stops with an error naming the record and returns no message for it

#### Scenario: The same record twice

- **WHEN** a session file holds the same Claude Code record twice, with one id, one time and one content
- **THEN** its message is returned once, and the second record is counted as left out

#### Scenario: One record id and time with two contents

- **WHEN** two user-role Claude Code records share an id and a time and differ in content
- **THEN** extraction stops with an error naming the record

#### Scenario: One record id at two times

- **WHEN** two Claude Code records share an id and differ in time
- **THEN** both are returned

#### Scenario: An id shared with an injected Codex record

- **WHEN** a Codex user message carries the id of an earlier user-role record of any kind, copied or not
- **THEN** extraction stops with an error naming that id

### Requirement: Content the extraction cannot read as text is named or stops the run

The extraction SHALL stop on Claude Code content that is neither text nor a list of blocks, SHALL name in the evidence how many blocks or parts of a returned message are not text, and SHALL treat a Codex text part whose text is not a string as a part that is not text.

#### Scenario: Content that is neither text nor a list of blocks

- **WHEN** a Claude Code user record holds no content, an object, a number or a list of bare strings
- **THEN** extraction stops with an error naming the record

#### Scenario: A picture beside typed text

- **WHEN** a Claude Code user record holds a picture block and typed text
- **THEN** the text is returned and the evidence says one block is not text

### Requirement: A Hermes message is one text under one identifier at one time

The extraction SHALL stop on a Hermes user row without a message uid, on rows that share a session and a message uid and hold different texts, on two session rows with one id, and on a timestamp that is not a time.

#### Scenario: Copies that hold different texts

- **WHEN** two rows share a session and a message uid and their texts differ by more than surrounding space
- **THEN** extraction stops with an error naming that uid

#### Scenario: A row without a message uid

- **WHEN** a user row has no message uid
- **THEN** extraction stops with an error

#### Scenario: Two session rows with one id

- **WHEN** the sessions table holds two rows with the same id
- **THEN** extraction stops with an error naming that id

#### Scenario: A timestamp that is not a time

- **WHEN** a user row's timestamp is out of range, missing or not a number
- **THEN** extraction stops with an error naming the message

### Requirement: A user-role message in a record the criteria do not know stops the run

The extraction SHALL stop when a message with the user's role sits in a record type the criteria list neither as read nor as a copy of what was sent to the model, and when a Hermes store holds a role the criteria do not list.

#### Scenario: A Claude Code record type the criteria do not know

- **WHEN** a record of an unlisted type carries a message with the user's role
- **THEN** extraction stops with an error naming that type

#### Scenario: A copy of a request sent to the model

- **WHEN** a record of a type listed as a copy carries a message with the user's role
- **THEN** it is neither returned nor counted

#### Scenario: A Codex envelope the criteria do not know

- **WHEN** a payload with the user's role sits in a record that is not a message handed to the model
- **THEN** extraction stops with an error naming the record's type

#### Scenario: A Hermes role the criteria do not know

- **WHEN** a store holds a message whose role is not listed
- **THEN** extraction stops with an error naming that role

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

The extraction SHALL leave out, and count, every user-role row the client produced itself, and every row of a delegate child session that no chat took over.

#### Scenario: A compaction summary

- **WHEN** a user-role row is marked as a compaction summary
- **THEN** it is not returned and is counted as left out

#### Scenario: A generated display kind

- **WHEN** a user-role row carries a display kind the criteria list as generated
- **THEN** it is not returned and is counted as left out

#### Scenario: A message the model's safety filter refused

- **WHEN** a user-role row carries the display kind of a refused message
- **THEN** it is returned as origin pending like any other message

#### Scenario: A row the gateway only observed

- **WHEN** a user-role row is marked as observed and not as a prompt
- **THEN** it is not returned and is counted as left out

#### Scenario: A delegate child session

- **WHEN** a session is marked as delegated from another session
- **THEN** none of its messages is returned and each is counted as left out

#### Scenario: A delegate session that a chat took over

- **WHEN** a session marked as delegated is also marked as a chat's own
- **THEN** its messages are returned as origin pending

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

### Requirement: Messages are sorted by evidence of origin

The extraction SHALL sort each text message of a session record by the origin the record itself states, and SHALL record a message as the person's own words only when the record states that a person sent it.

#### Scenario: A message the record attributes to a person

- **WHEN** a text record states that a person sent it
- **THEN** it is returned as the person's own words, with the evidence used

#### Scenario: A message relayed from another session

- **WHEN** a text record states that another session sent it
- **THEN** it is returned as relayed, with the sender named, and not as the person's own words

#### Scenario: A generated record

- **WHEN** a text record is a background notification, a scheduled or automatic prompt, a summary, a command or command output
- **THEN** it is not returned as a message and is counted as left out

#### Scenario: A message sent while the agent was working

- **WHEN** a message reached the session while the agent was working, and the record stores it apart from ordinary messages
- **THEN** it is returned in the class its stated origin gives it, the same as an ordinary message

#### Scenario: A message with no evidence of origin

- **WHEN** a text record carries nothing that states who sent it or that it was generated
- **THEN** it is returned as origin pending, and not as the person's own words

### Requirement: Words are kept verbatim with provenance

The extraction SHALL return each message with its text unchanged, a SHA-256 hash of that text, and the agent, session, message identifier and time it came from.

#### Scenario: A typed message preceded by a reminder block

- **WHEN** a person's message is stored after a reminder block the client added
- **THEN** the returned text is exactly what the person sent, without the reminder block

#### Scenario: Many reminder blocks before typed words

- **WHEN** a person's message holds many reminder blocks the client added, as blocks of their own
  or at the front of one text block, followed by the person's typed words
- **THEN** the extraction finishes in time that does not grow with the number of blocks; blocks
  holding only reminders are dropped, and a text block holding more than reminders keeps its text

### Requirement: A control reply is recorded with its question

The extraction SHALL return a reply given through a question control together with the question it answers. Buttons whose call was refused before it ran were never shown, so they answer nothing. A message that is not shown to have been sent after the buttons were offered answers nothing.

#### Scenario: An answered question form

- **WHEN** a question form was answered
- **THEN** each answer is returned as a control reply with its question

#### Scenario: A reply equal to an offered button

- **WHEN** a person's message equals a label of the buttons offered just before it, with no other user-role record between the offer and the message apart from a tool's result
- **THEN** it is returned as a control reply with the question those buttons asked

#### Scenario: A reply equal to a button offered earlier

- **WHEN** a person's message equals a label of offered buttons, and a form the agent asked later, a form's answer, a relayed message, a generated record or a message of unstated origin lies between the offer and the message
- **THEN** it is returned as the person's own words, with no question attached

#### Scenario: A message sent before the buttons were offered

- **WHEN** a message sent while the agent worked stands in the record after buttons that the agent offered meanwhile, and equals one of their labels
- **THEN** it is returned as the person's own words, with no question attached, and what follows it does not answer those buttons either

#### Scenario: Buttons refused before they were shown

- **WHEN** the call that offered buttons has a result that is an error the criteria mark as a refusal before the call ran, and a person's message equals one of their labels
- **THEN** the message is returned as the person's own words, with no question attached, and options of a shape the criteria do not know do not stop the extraction

#### Scenario: Buttons whose options cannot be read

- **WHEN** a call offers options that are not objects, its result marks no refusal, and a person's message follows
- **THEN** the extraction stops with an error naming the control

### Requirement: Unknown structure stops the run

The extraction SHALL stop with an error that names the unknown value when a record states an origin the criteria do not know, and SHALL report how many messages it returned in each class and how many lines it could not read.

#### Scenario: An origin the criteria do not know

- **WHEN** a record states an origin that is not in the criteria
- **THEN** extraction stops with an error naming that origin and returns no messages

#### Scenario: A line that cannot be read

- **WHEN** one line of the record is not valid JSON
- **THEN** the other messages are returned and the report counts one unreadable line

### Requirement: Two statements of origin must agree

The extraction SHALL compare the prompt source a record states with the origin it states. A message whose origin is a person and whose prompt source marks generated content SHALL be returned as origin pending and counted as a contradiction. A person's origin beside a prompt source the criteria do not list SHALL stop the run.

#### Scenario: A person's origin beside an agreeing prompt source

- **WHEN** a record states a person as its origin and a prompt source the criteria list as agreeing with a person's input
- **THEN** the message is returned as the person's own words with the origin as its evidence

#### Scenario: A person's origin beside a generated prompt source

- **WHEN** a record states a person as its origin and a prompt source the criteria list as generated
- **THEN** the message is returned as origin pending, its evidence names both statements, and one contradiction is counted

#### Scenario: A person's origin beside an unknown prompt source

- **WHEN** a record states a person as its origin and a prompt source that is not in the criteria
- **THEN** extraction stops with an error naming that prompt source

### Requirement: A client version outside the checked list is counted

The extraction SHALL read the client version from each record that carries it and count one
`unchecked_version` for each record whose version is not in the criteria's `checked_versions`. A
version not in the list does not stop the run.

#### Scenario: A session record from a checked client version

- **WHEN** a system record carries a client version that is in the criteria's `checked_versions`
- **THEN** no unchecked version is counted and extraction continues

#### Scenario: A session record from an unchecked client version

- **WHEN** a system record carries a client version that is not in the criteria's
  `checked_versions`
- **THEN** one `unchecked_version` is counted and extraction continues with the remaining records

#### Scenario: A Codex session header from an unchecked client version

- **WHEN** a Codex session header carries a client version that is not in the criteria's
  `checked_versions`
- **THEN** one `unchecked_version` is counted and extraction continues

### Requirement: A plugin's message is not recorded as the person's own words

The Claude Code criteria SHALL give the origin kind the client writes for a plugin's command the
class `other`, so that the record's text is kept verbatim with its provenance and left out of the
person's words. An origin kind the criteria do not name SHALL still stop the run.

#### Scenario: A plugin's command in a session record

- **WHEN** a user-role record states `origin.kind` = `plugin`
- **THEN** the record is left out of the messages, counted under `origin.kind=plugin`, and the run
  continues

#### Scenario: An origin kind the criteria do not name

- **WHEN** a user-role record states an origin kind the criteria do not name
- **THEN** the run stops with `UnknownFormat` naming the kind

### Requirement: A session record is read from where the previous read stopped

A read of a session record SHALL accept the place a previous read stopped, return only what is new
from there, and return the place this read stopped. For a log the place SHALL hold the byte after
the last whole line read, that line's length and hash, and the extraction state carried across
reads. For a store it SHALL hold the last row read of the session.

#### Scenario: A log that grew

- **WHEN** a read is given the place a previous read of the same log stopped at, and the log has
  lines after it
- **THEN** only those lines are read, and the messages they state are returned with the place after
  them

#### Scenario: A log rewritten since

- **WHEN** the log is shorter than the place, or the bytes at the place no longer hash the same
- **THEN** the log is read from its start, and a message already returned is not returned twice

#### Scenario: A line still being written

- **WHEN** the log ends in a line without its line feed
- **THEN** that line is left for a later read, and the place stops before it

#### Scenario: A store that grew

- **WHEN** a read is given the place of a previous read of a store, and the store holds rows after
  it
- **THEN** only those rows are read, and a message already returned is not returned again

#### Scenario: A store row changed in place

- **WHEN** a row before the place changed in place
- **THEN** it is not read again: the client changes only the flags that say which stored copy of a
  message stands, and a message's text does not change

#### Scenario: A Codex completed item carried in the place

- **WHEN** a Codex completed item was carried in the place, and a later read holds the message it
  completes
- **THEN** the message is returned with its message record's id and time and the completed item's
  id as `completed_id`, and the place holds the item's id, time and a fingerprint of its text,
  never the text

#### Scenario: A Codex message waiting for its completed item

- **WHEN** a message is returned without its completed item
- **THEN** the place carries a fingerprint of its text, never the text

#### Scenario: A Codex message completed after it was returned

- **WHEN** a completed item arrives for a message an earlier read already returned
- **THEN** no message is returned for it, the item is matched to the fingerprint of the message
  already returned and dropped, and the read goes on, because a read that stopped would fail every
  later read of the same bytes

#### Scenario: A Codex completed item whose text differs from the waiting message

- **WHEN** a completed item arrives in a later read for a message already returned, and its text
  differs from that message's
- **THEN** extraction stops with an error naming the completed item

### Requirement: An unclassified host message is not recorded as the person's own words

The extraction SHALL leave out a Claude Code user-role record whose `origin.kind` is `unclassified`,
count it under `origin.kind=unclassified`, and never record it as the person's own words. An origin
kind the criteria do not name SHALL still stop the run.

#### Scenario: A host-injected message in a session record

- **WHEN** a user-role record states `origin.kind` = `unclassified` and a later record states
  `origin.kind` = `human`
- **THEN** the host-injected record is left out of the messages, counted under
  `origin.kind=unclassified`, and the run continues to return the later record

#### Scenario: An origin kind the criteria do not name

- **WHEN** a user-role record states an origin kind the criteria do not name
- **THEN** the run stops with `UnknownFormat` naming the kind

### Requirement: A form answer is a text or a list of texts

The extraction SHALL return a Claude Code form answer that is a list of texts as one control reply:
the texts that are not blank, in the order the record states them, joined by `"; "`. A form answer
that is neither a text nor a list of texts SHALL stop the run.

#### Scenario: A multi-select answer

- **WHEN** a Claude Code record answers a known form with a list of two texts
- **THEN** one control reply holds both in order, joined by `"; "`

#### Scenario: A list with nothing in it

- **WHEN** a Claude Code record answers a known form with an empty list or a list of blank texts
- **THEN** no message is returned for it and it is counted as left out

### Requirement: What a client writes again is judged once

A client may write a part of a session's history into its record again. The extraction SHALL judge each
question and each user-role record of a Claude Code session the first time alone, in one read and across
reads. The words it returns and the questions it logs SHALL be those of the same history written once.

#### Scenario: A refused approval

- **WHEN** the person answered "No", the record then holds the history again up to the question, and the person types "Yes"
- **THEN** "Yes" is returned as the person's own words, with no question attached

#### Scenario: A question refused before it was shown

- **WHEN** the record holds such a question again without its refusal
- **THEN** the question is not logged as shown

#### Scenario: A question that still waits

- **WHEN** the record holds a part of the history again while a question with buttons waits for its answer
- **THEN** the person's next message can still answer it

#### Scenario: A question that was withdrawn or never shown

- **WHEN** the record holds such a question again
- **THEN** no message answers it

#### Scenario: A session read before by an earlier version

- **WHEN** an update continues a session whose cursor does not say what was judged
- **THEN** what lies before the cursor is read once more, over several updates where one is too short, nothing of it is returned again, and the reading goes on from there; a record cut or replaced meanwhile is read from its start as a new one

### Requirement: A Claude Code turn the client started itself is never the person's own words

The extraction SHALL leave out a Claude Code user-role record whose `origin.kind` is
`auto-continuation`, count it under `origin.kind=auto-continuation`, and never record it as the
person's own words. An origin kind the criteria do not name SHALL still stop the run.

#### Scenario: A record the client writes for a turn it started itself

- **WHEN** a user-role record states `origin.kind` = `auto-continuation`, with the prompt source
  `system`, the turn origin `auto_continuation` and the record marked as generated
- **THEN** its text is left out of the messages, counted under `origin.kind=auto-continuation`,
  and the run continues

#### Scenario: A kind the criteria do not name

- **WHEN** a user-role record states an origin kind the criteria do not name
- **THEN** extraction stops with `UnknownFormat` naming the kind

### Requirement: A session's history sets live in a companion file

For a Codex log and a Hermes store, the history sets the extraction carries across reads SHALL
live in an append-only companion file beside the place, one JSON entry per line, read and
appended incrementally. The place SHALL hold only a marker that the companion file is used.

#### Scenario: A history set kept in a companion file

- **WHEN** a Codex log or a Hermes store is read with a companion file path
- **THEN** the ids and triggers the read carried before are read from the companion file, the
  place holds a marker that the companion file is used and no list of them, and the entries this
  read added are appended to the companion file once the words are stored

#### Scenario: A place written before the companion file

- **WHEN** a place still holds the history sets and a companion file path is given
- **THEN** the sets are taken from the place and appended to the companion file once

#### Scenario: A companion line cut mid-write

- **WHEN** a line of the companion file is not a JSON list of strings
- **THEN** it is ignored, and the next read appends the entry it carried again
