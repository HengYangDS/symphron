# delivery Specification

## Purpose

Puts the record's view in front of a coding agent's session at the lifecycle moments the
agent offers, and reports plainly whether that delivery happens where it is enabled.

## Requirements

### Requirement: The delivery hook acts only where it is enabled

The Codex delivery hook SHALL produce output and write its log only when the session's working directory is inside a directory the person has enabled.

#### Scenario: A session in an enabled directory

- **WHEN** a lifecycle event runs in a session whose working directory is inside an enabled directory
- **THEN** the hook prints one line naming the event and its source, and logs the event, its source and the session

#### Scenario: A session elsewhere

- **WHEN** a lifecycle event runs in a session whose working directory is not inside an enabled directory
- **THEN** the hook prints nothing and writes nothing

### Requirement: The delivery hook never blocks a turn

The Codex delivery hook SHALL exit successfully without output when it cannot read its input or its settings.

#### Scenario: Input that cannot be read

- **WHEN** the hook receives input that is not the expected payload
- **THEN** it exits successfully and prints nothing

### Requirement: The Claude Code hook serves only the sessions it is configured for

The Claude Code hook SHALL act only for a session whose working directory lies inside the scope of a
record in the person's configuration, or that a record names while it also declares a scope, and
only until that record's end date. A record names a session when its `sessions` list the session's
id or its `conversations` list the conversation id the client states for the session, in a client
the host started rather than one another client started.

#### Scenario: A session not listed

- **WHEN** the hook runs for a session no record lists and whose working directory lies inside no
  record's scope
- **THEN** it prints nothing and changes nothing

#### Scenario: A session inside a scope

- **WHEN** the hook runs for a session whose working directory lies inside a record's scope, before
  that record's end date
- **THEN** it serves the session as this capability states

#### Scenario: A session outside every scope

- **WHEN** the hook runs for a session whose working directory lies inside no record's scope and no
  record names it
- **THEN** it prints nothing and changes nothing

#### Scenario: A record with session ids and no scope

- **WHEN** a record names the session and declares no scope
- **THEN** the hook serves the session, as a declaration written before scopes existed does

#### Scenario: A conversation continued under a new session id

- **WHEN** a record's `conversations` list an id, and a client the host started states that id for a
  session whose own id the record does not list
- **THEN** the hook serves the session

#### Scenario: A client started by a client of the conversation

- **WHEN** a record's `conversations` list an id the client states for a session whose own id the
  record does not list, and the client process running the hook holds, in its own environment, the
  variable the client sets only in the processes it starts
- **THEN** the hook does not serve the session, logs no delivery and reads nothing

#### Scenario: A client process whose environment cannot be read

- **WHEN** a record's `conversations` list an id the client states for a session, and the client
  process's environment cannot be read or its process id is not a number
- **THEN** the hook serves the session

#### Scenario: A session whose client states no conversation id

- **WHEN** the client states no conversation id for a session
- **THEN** the session is named only by its own id

#### Scenario: A record past its end date

- **WHEN** the hook runs after the end date of the record that would serve the session
- **THEN** it prints nothing and changes nothing

#### Scenario: A configuration that cannot be used

- **WHEN** the configuration cannot be read or parsed, or a record lacks an absolute body path or an
  end date written as a date, or two records share a name or ledgers, or two records' scopes overlap,
  or one session or one conversation is listed by two records in force
- **THEN** on a prompt or a session start the hook tells the person, naming the configuration and the
  fault, and serves no session; at the end of a turn it prints nothing; nothing is written

### Requirement: The Claude Code hook projects the record at the moments the agent offers

The Claude Code hook SHALL put the record's projection in front of the model on each prompt and when a session is resumed or compacted, and SHALL log each delivery.

#### Scenario: A prompt

- **WHEN** the person submits a prompt in a served session
- **THEN** the hook returns the projection as context for that prompt and logs the delivery with its size and what was shortened or cut

#### Scenario: A resumed or compacted session

- **WHEN** a served session starts again after a resume or a compaction
- **THEN** the hook returns the projection with a line saying that earlier projections in the conversation are replaced

#### Scenario: A projection that cut items

- **WHEN** the projection shortened or cut items or exceeded its budget
- **THEN** the hook also returns a short message for the person naming the counts

### Requirement: The Claude Code hook updates the ledgers at the end of each turn

At the end of each turn the Claude Code hook SHALL store what is new in the session records of the sessions the record serves, reading each from where the previous update stopped, and SHALL keep the time and outcome of the update, what remains to be read, and the control questions whose call has no result yet, beside the ledgers.

#### Scenario: A turn ends

- **WHEN** a turn of a served session ends
- **THEN** the new words and questions of its record are stored and the update is recorded as successful with its time

#### Scenario: A second turn ends

- **WHEN** a turn ends after an update that read the session's record to its end
- **THEN** only the lines written since are read, and the words and questions they hold are stored

#### Scenario: A record rewritten since the last update

- **WHEN** the session's record is shorter than where the last update stopped, or its last line read then is no longer the same
- **THEN** the record is read again from its start and nothing already stored is stored twice

#### Scenario: A line still being written

- **WHEN** the record ends in a line without its line feed
- **THEN** that line is left for a later update and is not reported as unreadable

#### Scenario: A question whose control call has no result yet

- **WHEN** an update stops after an assistant record whose control call has no result yet
- **THEN** its questions are stored by the update that reads the result, with the positions a whole read gives, and not at all if the call was refused before it was shown

#### Scenario: The other sessions of the record

- **WHEN** a turn ends and the record's `sessions` name, or the record has read before, other session records that hold lines not yet read
- **THEN** after the turn's own session those records are read from where they stopped, or from their start, and their words and questions are stored under their own sessions

#### Scenario: A named session whose record is not found

- **WHEN** a session the record names has no record beside the current one and none the update read before
- **THEN** the status names that session and nothing is read for it

#### Scenario: The record cannot be read

- **WHEN** a session record the update reads has a shape the extraction or the question log does not know, or a line that is not readable JSON
- **THEN** nothing the update read from that record is stored, its place does not move, the other session records are still read, the failure is recorded beside the ledgers naming the record, and the next projection says that the update failed and why

#### Scenario: The session's own record is not there

- **WHEN** the record a turn's end names for its session is not there
- **THEN** the update is recorded as failed, naming the path

#### Scenario: A session the record no longer names

- **WHEN** a record that names sessions no longer names one it read before
- **THEN** that session's record is not continued

#### Scenario: An update stopped before it finished

- **WHEN** an update is stopped from outside after it started
- **THEN** its status still says it started and has not finished, and the next projection says so

#### Scenario: An update that reaches its time limit

- **WHEN** reading and storing take longer than the update's limit, which is the hook's declared timeout less a declared allowance
- **THEN** what was stored stays stored, the place read from moves only past what was all stored, the status says how much remains, and the next turn's end continues

#### Scenario: Two sessions share a record

- **WHEN** two sessions listed by one record end turns, one update failing and the other succeeding
- **THEN** each session's next projection states the outcome of that session's own last update

#### Scenario: A control question waiting for its call result is counted

- **WHEN** an update ends with a control question whose call has no result yet
- **THEN** the status counts that question, and the next projection says how many questions wait for their result

### Requirement: The Claude Code hook never blocks a turn and never hides a failure

The Claude Code hook SHALL exit without blocking the agent on any failure, and SHALL put a failure of the projection in front of the agent in place of the projection.

#### Scenario: The projection fails

- **WHEN** the projection cannot be made, for example because the body is missing
- **THEN** the hook returns a short context naming the failure and the body's path, and exits successfully

#### Scenario: The hook itself fails

- **WHEN** the hook fails before it can project, for example because its package cannot be imported
- **THEN** on a prompt or a session start it returns a short context naming the failure, at the end of a turn it prints nothing, and it exits successfully

#### Scenario: The payload cannot be read

- **WHEN** the hook's input is not a payload it can read, is nested too deeply to parse, or names a session or start source that is not plain text
- **THEN** it prints nothing and exits successfully

#### Scenario: The command cannot run

- **WHEN** the `symphron` command is missing or fails before it can answer, on a prompt, a session start or the end of a turn
- **THEN** the client's own report of the failed hook is the only signal: symphron writes no projection and no delivery line, and the turn is not blocked

#### Scenario: A configuration fault on any session start

- **WHEN** `config.toml` cannot be used and a session starts with any source, including `startup`
- **THEN** the hook returns the system message naming the configuration and the fault, and does not stay silent

### Requirement: The installed command carries what it reads

The package SHALL ship every data file it reads at run time, so that an installed copy works without the source tree.

#### Scenario: A package built from the source

- **WHEN** a wheel is built from the repository
- **THEN** it holds the conventions and every agent's criteria file

### Requirement: The Hermes hook serves only the sessions it is configured for

The Hermes hook SHALL act only for a session whose working directory lies inside the scope of a
record in the person's configuration, or that a record names while it also declares a scope, and
only until that record's end date.

#### Scenario: A session not listed

- **WHEN** the hook runs for a session id no record lists and whose working directory lies inside no
  record's scope
- **THEN** it prints nothing and exits successfully

#### Scenario: A session inside a scope

- **WHEN** `pre_llm_call` runs for a session whose working directory lies inside a record's scope
- **THEN** the hook serves it as this capability states

#### Scenario: A session outside every scope

- **WHEN** the hook runs for a session whose working directory lies inside no record's scope and no
  record names it
- **THEN** it prints nothing and writes no delivery log

#### Scenario: A record past its end date

- **WHEN** the only record that would serve the session ended before today
- **THEN** the hook prints nothing and writes no delivery log

### Requirement: The Hermes hook projects the record at each turn

The Hermes hook SHALL put the record's projection in front of the model on each turn, within the character budget the projection fixes, and SHALL log each delivery with its size and what was shortened or cut.

#### Scenario: A turn begins

- **WHEN** `pre_llm_call` runs for a served session
- **THEN** the hook prints one JSON object whose `context` is the projection, and the record's delivery log gains one entry

#### Scenario: The projection fails

- **WHEN** the projection raises
- **THEN** the hook prints a context naming the failure and the body's path, exits successfully, and no delivery is logged

### Requirement: The Hermes hook updates the ledgers at the end of each turn

At the end of each turn the Hermes hook SHALL extract the session's words from its store, reading the rows stored since the previous update, store what is new, keep the time and outcome of the update, the place it read to and the rows left to read beside the ledgers, stop at the configured time limit and continue at the next turn's end, and fail the update when a row it read is not readable. A control reply keeps its question with the word; the hook writes no question log for the session.

#### Scenario: A turn ends

- **WHEN** `post_llm_call` runs for a served session
- **THEN** the words not stored yet are stored and the update's time and outcome are written beside the ledgers, and the hook prints nothing

#### Scenario: A second turn ends

- **WHEN** a turn ends after an update that read the store to its last row
- **THEN** only the rows stored since are read, and a message the earlier update returned is not returned again

#### Scenario: A row changed in place

- **WHEN** a row the earlier update read changed in place
- **THEN** it is not read again: the client changes only the flags that say which stored copy of a message stands, and a message's text does not change

#### Scenario: An update reaches its time limit

- **WHEN** storing has not finished at the configured time limit
- **THEN** the update stops there, records that it was stopped and how many rows remain to read, and the next turn's end continues from what was stored and the next projection says rows remain

#### Scenario: A row the update cannot read

- **WHEN** the Hermes read leaves rows it cannot read
- **THEN** the update is recorded as failed naming the count, the next projection says the update failed and why, and the turn is not blocked

#### Scenario: The payload cannot be read

- **WHEN** standard input is not a JSON object or names no event
- **THEN** the hook prints nothing and exits successfully

### Requirement: The Codex hook serves only the sessions it is configured for

The Codex hook SHALL act only for a session whose working directory lies inside the scope of a record in the person's configuration, or that a record names while it also declares a scope, and only until that record's end date.

#### Scenario: A session not listed

- **WHEN** the hook runs for a session id no record lists and whose working directory lies inside no record's scope
- **THEN** it prints nothing and exits successfully

#### Scenario: A session inside a scope

- **WHEN** the hook runs for a session whose working directory lies inside a record's scope
- **THEN** it serves the session as this capability states

#### Scenario: A session outside every scope

- **WHEN** the hook runs for a session whose working directory lies inside no record's scope and no record names it
- **THEN** it prints nothing and exits successfully

#### Scenario: A record past its end date

- **WHEN** the only record that would serve the session ended before today
- **THEN** it prints nothing and writes no delivery log

#### Scenario: A configuration fault on any session start

- **WHEN** `config.toml` cannot be used and a session starts with any source, including `startup`
- **THEN** the hook returns the system message naming the configuration and the fault, and does not stay silent

### Requirement: The Codex hook projects the record when the client turns to the model

The Codex hook SHALL put the record's projection in front of the model on a `SessionStart` that
resumes or follows a compaction, and on every prompt, within the character budget the projection
fixes, and SHALL log each delivery with its size and what was shortened or cut.

#### Scenario: A resumed or compacted session starts

- **WHEN** `SessionStart` runs with `source` `resume` or `compact` for a served session
- **THEN** the hook prints one JSON object whose `hookSpecificOutput.additionalContext` is the
  projection, and the record's delivery log gains one entry

#### Scenario: A prompt is submitted

- **WHEN** `UserPromptSubmit` runs for a served session
- **THEN** the hook prints one JSON object whose `hookSpecificOutput.additionalContext` is the
  projection, and the record's delivery log gains one entry

#### Scenario: Another source starts the session

- **WHEN** `SessionStart` runs with a `source` that is neither `resume` nor `compact`
- **THEN** the hook prints nothing

#### Scenario: The projection fails

- **WHEN** the projection raises
- **THEN** the hook prints a context naming the failure and the body's path, exits successfully, and
  no delivery is logged

### Requirement: The Codex hook updates the ledgers at the end of each turn

At the end of each turn the Codex hook SHALL extract the session's words from its transcript, reading
the lines written since the previous update, store what is new, and keep the time and outcome of the
update, and the place it read to, beside the ledgers, stopping at the configured time limit and
continuing at the next turn's end.

#### Scenario: A turn ends

- **WHEN** `Stop` runs for a served session and the payload names its transcript
- **THEN** the words not stored yet are stored and the update's time and outcome are written beside
  the ledgers, and the hook prints nothing

#### Scenario: A second turn ends

- **WHEN** a turn ends after an update that read the transcript to its last whole line
- **THEN** only the lines written since are read, and the messages they hold are stored

#### Scenario: A transcript rewritten since

- **WHEN** the transcript is shorter than the place the last update read to, or its bytes there are
  no longer the same
- **THEN** the transcript is read from its start and nothing already stored is stored twice

#### Scenario: A place that does not move

- **WHEN** an update reads lines and the store refuses or stops before storing them
- **THEN** the place stays where it was and the next turn's end reads those lines again

#### Scenario: An update reaches its time limit

- **WHEN** storing has not finished at the configured time limit
- **THEN** the update stops there, records that it was stopped, and the next turn's end continues
  from what was stored

#### Scenario: The payload cannot be read

- **WHEN** standard input is not a JSON object or names no event
- **THEN** the hook prints nothing and exits successfully

### Requirement: A session start outside every scope says so

On a session start whose working directory lies inside no record's scope, an agent the person has
enabled SHALL receive one line saying that no record covers the directory and naming the check
command, and the hook SHALL write no delivery.

#### Scenario: A session started elsewhere

- **WHEN** a session starts in a directory inside no record's scope, for an agent the person enabled
- **THEN** the hook returns one line naming the directory and the check command, and logs no
  delivery

#### Scenario: A session started inside a scope

- **WHEN** a session starts inside a record's scope
- **THEN** no such line is returned, and the projection is delivered as this capability states

### Requirement: A projection states its times in the host's local time

Each delivery hook SHALL put in the projection's context the time it was made, in the host's local
time with its UTC offset, saying on a prompt that the turn's message arrived then, and SHALL state
the time of the last ledger update in the same form, while the ledgers, the status and the delivery
log keep their times in UTC.

#### Scenario: A prompt

- **WHEN** a prompt of a served session brings a projection (Claude Code or Codex
  `UserPromptSubmit`, Hermes `pre_llm_call`)
- **THEN** the context says that the turn's message arrived at the hook's time, written as the local
  date, time and UTC offset

#### Scenario: A resumed or compacted session

- **WHEN** Claude Code or Codex receives a projection at a session start
- **THEN** the line saying earlier projections are replaced stays first, and the next line says when
  the projection was made, in the same form

#### Scenario: The ledger update

- **WHEN** the ledgers of the session were updated, or an update failed or has not finished
- **THEN** the status line states that time in the host's local time with its offset, and the status
  file keeps it in UTC

#### Scenario: A status time the hook did not stamp

- **WHEN** the status holds a time that is not in the hook's stamp form, or one the local clock
  cannot show
- **THEN** the status line shows it as stored, and the projection is still made

### Requirement: The Claude Code hook proposes a reading when a judge is configured

When the configuration names a judge sidecar and a Claude Code turn ends, the hook SHALL, after
the ledgers are updated, judge the latest own or control message the words ledger holds for the
served session, as stored and with any context redacted the same way, only when it has no proposal
entry yet. The answer SHALL go to a proposals ledger beside the ledgers, holding the redacted
question and hash, never to the words, question or reading ledgers or the body. Without a judge
nothing is written.

#### Scenario: A turn ends without a stored person message

- **WHEN** `Stop` runs and the words ledger holds no message of the served session whose source is
  the person's own or a control reply
- **THEN** the sidecar is not run and no proposal entry is written

#### Scenario: A message stored by another session's turn end

- **WHEN** a turn ends for a session whose latest own or control message was stored by another
  session's update and has no proposal entry yet
- **THEN** the sidecar is run for that message and one proposal entry is stored for it

#### Scenario: A message that already has a proposal

- **WHEN** `Stop` runs and the session's latest own or control message already has a proposal entry
- **THEN** the sidecar is not run and no entry is written

#### Scenario: A judged message holds a secret

- **WHEN** the person's stored message, or the question a control reply answers, holds a token the
  scanner recognises
- **THEN** the sidecar receives the text and question with the token replaced by a mark, the
  proposal entry holds the mark and the hash of the redacted text, and no line of the proposals
  ledger holds the token

#### Scenario: A judged turn holds a secret

- **WHEN** the previous agent turn sent as the judge's context holds a token the scanner
  recognises
- **THEN** the sidecar receives that turn with the token replaced by a mark, or receives no
  context when the deadline leaves no time to scan it

#### Scenario: Two answers of one form whose questions redact alike

- **WHEN** both answers of a form have questions that become the same text once redacted and each
  is judged
- **THEN** each has its own proposal entry, carrying its own position among the form's answers

### Requirement: An abstention is stored in place of a failed answer

The judge wait SHALL not exceed the update's remaining time. When the sidecar is still running at
its time limit, the sidecar and every process it started in its process group SHALL be stopped.
Every failure SHALL be
stored as an abstention naming its reason without blocking the turn. An agreement answer SHALL be
stored only when the record's agree list matches the whole message and a restatement is stored.

#### Scenario: A turn ends with a judge configured

- **WHEN** `Stop` runs for a served session whose configuration names a judge sidecar, and the
  words ledger holds a message the person typed for that session with no proposal entry yet
- **THEN** the hook runs the sidecar once for the latest such message, appends one proposal
  entry to the proposals ledger beside the record's ledgers, leaves the words, question and
  reading ledgers and the body as they were, and prints nothing

#### Scenario: No judge is configured

- **WHEN** `Stop` runs and the configuration names no judge sidecar
- **THEN** the hook writes no proposals ledger and no proposal entry

#### Scenario: Only messages that are not the person's

- **WHEN** `Stop` runs and the words ledger holds no own or control message for the session, only
  relayed or pending messages
- **THEN** the sidecar is not run and no proposal entry is written

#### Scenario: The sidecar cannot be run

- **WHEN** the configured command is missing or cannot be started, exits with an error, or writes
  output that is not a JSON object
- **THEN** an abstention entry naming the reason is appended, the hook exits successfully, and
  the update's status stays successful

#### Scenario: The sidecar's answer names a kind that is not text

- **WHEN** the sidecar's JSON answer has a `kind` that is not a string, such as a list or an object
- **THEN** an abstention entry naming that kind is appended, the hook exits successfully, and the
  update's status stays successful

#### Scenario: The sidecar reaches its time limit

- **WHEN** the sidecar has not answered by the smaller of its configured time and the update's
  remaining time
- **THEN** the sidecar and the processes it started in its process group are stopped, an
  abstention entry naming the deadline is appended, and the hook exits successfully

#### Scenario: The judge configuration cannot be used

- **WHEN** the `[judge]` table is malformed
- **THEN** the ledgers are still updated and an abstention entry naming the fault is appended

#### Scenario: A second Stop for the same message

- **WHEN** `Stop` runs again for a turn whose message already has a proposal entry
- **THEN** the sidecar is not run and no second entry is stored for that message

#### Scenario: An agreement answer

- **WHEN** the sidecar answers `confirm`, `reject` or `no_change` for a message whose whole text
  does not match the record's agree list, or when no restatement is recorded for the session
- **THEN** the stored answer is `ambiguous` with a reason that the agreement is not on the
  record's evidence

### Requirement: The proposals ledger is listed for the person

`symphron proposals` SHALL read the proposals beside the ledgers of each record in force, or of the record named by `--record`, and SHALL print one card per message from its latest answer, one line per abstention with its reason, and a count of `unrelated` answers. `--limit` SHALL cap the cards of each record. A ledger it cannot read SHALL be reported as an error naming the fault, without a traceback. It SHALL read only.

#### Scenario: Proposals were stored

- **WHEN** `symphron proposals` runs for records whose proposals ledger holds entries
- **THEN** it prints each proposal's kind, reading, confidence and evidence with the message it judged, each abstention's reason, and the count of `unrelated` answers, and exits 0

#### Scenario: A named record and a limit

- **WHEN** `symphron proposals --record NAME --limit N` runs
- **THEN** it lists only that record's proposals and at most `N` cards

#### Scenario: No proposals yet

- **WHEN** no record has a proposals ledger
- **THEN** it prints one line saying no proposal has been stored and exits 0

#### Scenario: A message judged again

- **WHEN** a message has more than one answer in the proposals ledger, such as a hook proposal and a rejudge entry
- **THEN** one card is printed for it, from its latest answer

#### Scenario: A limit on each record

- **WHEN** `--limit N` is given with more than one record in force
- **THEN** each record lists at most `N` cards

#### Scenario: A ledger that cannot be read

- **WHEN** a proposals, words or reviews ledger of a listed record does not fit its chain
- **THEN** the command prints an error naming the fault and exits 1, without a traceback

### Requirement: The judge's context is found from the end of the session record

The hook SHALL find the previous agent turn of the judged message by reading the Claude Code
session record from its end, so the bytes it reads grow with the distance between the end of the
record and that turn, not with the size of the record, and SHALL stop at the update's deadline.
The message SHALL be found by its record id alone. The turn found SHALL be the last assistant
record before the message that showed the person text or a control question.

#### Scenario: A long session record

- **WHEN** the judged message and the agent turn before it are the last records of a session
  record many times larger than one read block
- **THEN** the context is that agent turn's text, and at most two blocks of the record are read

#### Scenario: A turn longer than a block

- **WHEN** the agent turn before the message is one line longer than a read block
- **THEN** the whole turn is the context, cut to the context limit

#### Scenario: Records between the turn and the message

- **WHEN** other messages, side-chain records or tool calls that show nothing lie between the
  agent turn and the message
- **THEN** they are passed over and the agent turn is the context

#### Scenario: A message sent while the agent worked

- **WHEN** the judged message is stored from an attachment record with the message's record id
- **THEN** it is found, and the agent turn before it is the context

#### Scenario: The message is not in the record

- **WHEN** the session record does not hold the judged message
- **THEN** there is no context

#### Scenario: The deadline passes during the search

- **WHEN** the update's deadline passes before the search finds the message and the turn before it
- **THEN** the search stops and there is no context

### Requirement: The person reviews the judge's proposals in the terminal

`symphron proposals review` SHALL show each unreviewed card, one at a time, and read one answer
line for it. It SHALL append each verdict to `reviews.jsonl` beside the ledgers before showing
the next card, with the level and reading kept, the level and reading proposed and the seconds the
card was shown. A message with a stored verdict SHALL not be shown again.

#### Scenario: A card accepted as proposed

- **WHEN** the person answers a card with an empty line
- **THEN** a review entry with the verdict `accepted` and the proposed level and reading is stored

#### Scenario: A card accepted with another level or reading

- **WHEN** the person answers with a level's number, or with `e` and then a new reading
- **THEN** the review entry is `accepted` with that level or that reading, and records that the
  level or the reading was changed

#### Scenario: A card rejected

- **WHEN** the person answers `r`
- **THEN** the review entry is `rejected`

#### Scenario: A card skipped and the review stopped

- **WHEN** the person answers `s` for one card and `q` for the next
- **THEN** no entry is stored for either, the command ends, and both are shown at the next review

#### Scenario: A reviewed message

- **WHEN** a review entry is stored for a message
- **THEN** later reviews do not show its card

### Requirement: A review judges again what the hook could not answer in time

Before showing cards, a review SHALL judge again each message whose latest answer is an abstention whose reason starts with one of the conventions' retry reasons, with the review's time limit, and SHALL append the answer to `proposals.jsonl` as a `rejudge` entry, leaving the earlier entries as they were.

#### Scenario: An abstention for the deadline

- **WHEN** a message's latest answer is an abstention because the deadline was reached
- **THEN** the review runs the judge for it once, stores a `rejudge` entry, and shows its card when the new answer proposes a level

#### Scenario: An abstention for another reason

- **WHEN** a message's latest answer is an abstention for a reason not on the list
- **THEN** it is not judged again

#### Scenario: The person interrupts the re-judging

- **WHEN** the person presses Ctrl-C while the judge runs for a message
- **THEN** the review stops judging the rest, says the remaining messages stay for the next review, and prints no traceback

#### Scenario: No judge is configured

- **WHEN** a message is waiting to be judged again and no judge is configured
- **THEN** the review says so once and stops judging, leaving the messages for the next review

### Requirement: The review measures are printed

`symphron proposals --stats` SHALL print, from the reviews ledger, the accepted and rejected
cards, the share of accepted cards whose level and whose reading the person changed, the median and
mean seconds per card, and the cards and abstentions still waiting.

#### Scenario: Reviews stored

- **WHEN** reviews are stored for a record
- **THEN** the measures are printed for it

### Requirement: Accepted cards not yet in the body are listed and counted for the agent

`symphron proposals --accepted` SHALL list the accepted cards whose message no item of the body quotes, with the level and reading to write, and SHALL say when a card's message is not stored. A quote counts for a card whose message it is in alone, or that is contained in another accepted message or repeated. When there are any, the projection delivered to the agent SHALL carry one line with their number and that command.

#### Scenario: An accepted card not yet written

- **WHEN** a card is accepted and no item's words quote its message
- **THEN** `--accepted` lists it and the projection names one card waiting

#### Scenario: An accepted card written by the agent

- **WHEN** an item of the body quotes the accepted message
- **THEN** `--accepted` does not list it and the projection has no waiting line

#### Scenario: A quote two accepted messages share

- **WHEN** a body quote occurs in an accepted message that is contained in another accepted message, or in two accepted messages with the same text
- **THEN** the contained or repeated message counts as written, and only the longer message stays waiting when the body holds no quote unique to it

#### Scenario: An accepted card whose message is not stored

- **WHEN** an accepted card's message is not in the words ledger
- **THEN** `--accepted` keeps listing the card and states that its message is not stored

### Requirement: A proposal that cannot be stored is recorded in the session status

When a judge's answer cannot be appended to the proposals ledger, the hook SHALL record the failure in the served session's status without blocking the turn, and the next projection of that session SHALL state that the proposal was not stored and why, from the same status write that records the update's outcome. A message whose proposal entry is already stored SHALL keep that entry and record no failure.

#### Scenario: The proposal cannot be stored

- **WHEN** the proposal entry cannot be appended to the proposals ledger, for example because another writer holds its lock past the wait or the folder cannot be written
- **THEN** the words stored in that update stay stored, the session's status records the failure, the next projection of that session states that the proposal was not stored and why, and the hook exits successfully

#### Scenario: The failure joins the update's outcome

- **WHEN** a turn ends with a judge configured and the proposal cannot be stored, or the judge fails in a way its own handling does not catch
- **THEN** the session's status is written twice in that turn's end, once as the update starts and once with the update's outcome and the failure together, and the outcome stays successful

#### Scenario: A message whose proposal is already stored

- **WHEN** `Stop` runs again for a message that already has a proposal entry and the new entry differs from the stored one
- **THEN** the stored entry stays, no second entry is written, and the status records no failure

#### Scenario: A stored word that lacks a judge field

- **WHEN** the latest stored word of the session lacks a field the judge needs
- **THEN** no proposal is made, the session's status records the failure naming the missing fields, and the turn is not blocked
