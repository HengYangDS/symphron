# delivery Specification

## Purpose

Puts the record's view in front of a coding agent's session at the lifecycle moments the
agent offers, and reports plainly whether that delivery happens where it is enabled.

## Requirements

### Requirement: The delivery hook acts only where it is enabled

The Codex delivery hook SHALL produce output and write its log only when the session's working directory is inside a directory the person has enabled.

#### Scenario: A session in an enabled directory

- **WHEN** a lifecycle event runs in a session whose working directory is inside an enabled directory
- **THEN** the hook logs the event, its source and the session, and prints only the output the other requirements of this capability state for that event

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

The Claude Code hook SHALL put the record's projection in front of the model on the first prompt of a
session that has received none, and when a session is resumed, cleared, compacted or forked, and SHALL
log each delivery.

#### Scenario: A prompt

- **WHEN** the person submits the first prompt of a served session
- **THEN** the hook returns the projection as context for that prompt and logs the delivery with its size and what was shortened or cut

#### Scenario: A resumed or compacted session

- **WHEN** a served session starts again after a resume, a clear, a compaction or a fork
- **THEN** the hook returns the projection with a line saying that earlier projections in the conversation are replaced

#### Scenario: A projection that cut items

- **WHEN** the projection left out items or exceeded its budget
- **THEN** the hook also returns a short message for the person naming the count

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

#### Scenario: A session that another record names

- **WHEN** a record that names no session has read a session before, and another record in force names that session's id
- **THEN** the first record's updates at the end of other sessions' turns read it no further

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
- **THEN** its status still says it started and has not finished, and the first prompt after the update's
  time limit says so

#### Scenario: An update that reaches its time limit

- **WHEN** reading and storing take longer than the update's limit, which is the hook's declared timeout less a declared allowance
- **THEN** what was stored stays stored, the place read from moves only past what was all stored, the status says how much remains, and the next turn's end continues

#### Scenario: Two sessions share a record

- **WHEN** two sessions listed by one record end turns, one update failing and the other succeeding
- **THEN** the next projection of the session whose update failed says so, and the other session's
  does not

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
record in the person's configuration, that a record names while it also declares a scope, or whose
private chat a record names, and only until that record's end date.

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
resumes, forks or follows a compaction, and on the first prompt of a session that has received none, within
the character budget the projection fixes, and SHALL log each delivery with its size and what was
shortened or cut.

#### Scenario: A resumed or compacted session starts

- **WHEN** `SessionStart` runs with `source` `resume`, `fork` or `compact` for a served session
- **THEN** the hook prints one JSON object whose `hookSpecificOutput.additionalContext` is the
  projection, and the record's delivery log gains one entry

#### Scenario: A prompt is submitted

- **WHEN** `UserPromptSubmit` runs for the first time in a served session
- **THEN** the hook prints one JSON object whose `hookSpecificOutput.additionalContext` is the
  projection, and the record's delivery log gains one entry

#### Scenario: Another source starts the session

- **WHEN** `SessionStart` runs with `source` `startup`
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

Each delivery hook SHALL put in the context the time it was made, in the host's local time with its UTC
offset, saying on a prompt that the message arrived then, and SHALL state the times of the ledgers in the
same form and those of listed messages without the offset, while the ledgers, the status and the
delivery log keep their times in UTC. The time of an update that went well SHALL not be stated.

#### Scenario: A prompt

- **WHEN** a prompt of a served session brings a projection (Claude Code or Codex
  `UserPromptSubmit`, Hermes `pre_llm_call`)
- **THEN** the context says that the turn's message arrived at the hook's time, written as the local
  date, time and UTC offset

#### Scenario: A resumed or compacted session

- **WHEN** Claude Code or Codex receives a projection at a session start
- **THEN** the first line says when the projection was made, in the same form, and that it replaces
  every earlier projection

#### Scenario: The ledger update

- **WHEN** an update failed or has not finished, or none ran since the session's previous prompt
- **THEN** the line on the ledgers states the time of the last one in the host's local time with its offset, and the status
  file keeps it in UTC

#### Scenario: A status time the hook did not stamp

- **WHEN** the status holds a time that is not in the hook's stamp form, or one the local clock
  cannot show
- **THEN** the status line shows it as stored, and the projection is still made

### Requirement: Each hook applies the destination rule at the end of a turn

At the end of a turn, Claude Code's `Stop`, Codex's `Stop` and Hermes's `post_llm_call` SHALL,
after storing the turn's words, apply the acknowledgement rule of the record's destinations to
the record's words ledger, and record a mark of the record's words before storing when the record
has none. A rule that cannot append SHALL be recorded as the update's failure without blocking
the turn, and the words the update stored SHALL stay stored.

#### Scenario: A Claude Code turn ends

- **WHEN** a Claude Code turn of a served session ends and its words ledger holds a listed acknowledgement without a destination
- **THEN** the rule's entry is appended and the update's status is successful

#### Scenario: A Codex turn ends

- **WHEN** a Codex turn of a served session ends and its words ledger holds a listed acknowledgement without a destination
- **THEN** the rule's entry is appended and the update's status is successful

#### Scenario: A Hermes turn ends

- **WHEN** a Hermes turn of a served session ends and its store holds a listed acknowledgement without a destination
- **THEN** the rule's entry is appended and the update's status is successful

#### Scenario: The rule cannot write

- **WHEN** the destinations ledger cannot be appended at the turn's end
- **THEN** the stored words stay stored, the status records the failure, the hook exits successfully and the next projection states the failure

### Requirement: The hooks give the projection the session's directory and the prompt's text

On each delivery the Claude Code, Codex and Hermes hooks SHALL pass the session's current
directory and, when the event carries a prompt, its text into the projection. Claude Code and
Codex SHALL pass the payload's `cwd`, and its `prompt` on `UserPromptSubmit`; a session start that
resumes, clears, compacts or forks SHALL pass `cwd` and no prompt. Hermes SHALL pass the directory
its store states and `extra.user_message` of `pre_llm_call`. A value that is not text SHALL be passed as none.

#### Scenario: A Claude Code prompt

- **WHEN** a Claude Code prompt carries a directory and a prompt naming a path
- **THEN** the projection selects the items that apply to that directory or to that path

#### Scenario: A Claude Code resumed session

- **WHEN** a Claude Code session starts with `resume`, `clear`, `compact` or `fork`
- **THEN** the projection selects by the payload's directory and no prompt text

#### Scenario: A Codex prompt

- **WHEN** a Codex prompt carries a directory and a prompt naming a path
- **THEN** the projection selects the items that apply to that directory or to that path

#### Scenario: A Hermes turn

- **WHEN** Hermes `pre_llm_call` carries `extra.user_message` and the store states the session's directory
- **THEN** the projection selects the items that apply to that directory or to the paths the message names

### Requirement: A delivery fits what the client puts in front of the model

Where a client's criteria state a limit on the text a hook adds, the hook SHALL fit the projection
into what that limit leaves after the lines the hook writes around it, and SHALL use the record's
budget when that is smaller. The header and the delivery log SHALL count what was shortened and cut to
fit. When the items that are never cut exceed the limit by themselves, the projection SHALL say that
it is over budget.

#### Scenario: A budget larger than the client's limit

- **WHEN** a record declares a budget larger than the Claude Code limit, its full projection exceeds
  that limit, and a prompt arrives
- **THEN** the added text is within the limit and its header counts the items shortened or cut

#### Scenario: After compaction

- **WHEN** the same record is delivered after the session was compacted
- **THEN** the added text, with its line about the compaction, is within the limit

#### Scenario: A budget smaller than the client's limit

- **WHEN** a record declares a budget smaller than the client's limit
- **THEN** the projection keeps within the declared budget

### Requirement: A later prompt brings only what is new

On a prompt of a Claude Code or Codex session that holds the projection, the hook SHALL add only
trouble with the ledgers, the session's messages without a destination that it was not told of, the
items it does not hold as they are, and the held items that left force or apply elsewhere now. With
none of these it SHALL add nothing. When the items do not fit the budget it SHALL deliver the
projection, saying that it replaces the earlier ones and naming what left or changed.

#### Scenario: Nothing new

- **WHEN** a prompt follows a delivery and nothing changed, failed or waits for a destination
- **THEN** the hook prints nothing and the delivery log gains no entry

#### Scenario: An item changed

- **WHEN** an item's words or reading, or the agreement on it, changed since the session was told of it
- **THEN** the next prompt brings that item's lines and not those of unchanged items, and the prompt
  after it does not repeat them

#### Scenario: An item left force

- **WHEN** an item the session holds is done, replaced or withdrawn, or applies elsewhere now
- **THEN** the next prompt names the item and says so, whatever the session's directory

#### Scenario: A new directory or path

- **WHEN** a prompt comes from another directory or names a path, and items apply there that the session
  does not hold
- **THEN** the prompt brings those items once

#### Scenario: A message of another session

- **WHEN** only messages typed in other sessions have no destination, and the session was told their count
- **THEN** a later prompt does not mention them

#### Scenario: More changes than fit

- **WHEN** the changed items exceed the budget
- **THEN** the prompt brings the projection, with its counts, the items that left and the held items
  that changed

#### Scenario: More departures than one line names

- **WHEN** more items left than one line names
- **THEN** the line counts the rest, and the next prompt names them

#### Scenario: A message that still waits

- **WHEN** a message was listed as without a destination and still has none at the next prompt
- **THEN** that prompt does not list it again, and the next projection does

#### Scenario: A projection without room for the waiting messages

- **WHEN** a projection leaves out the section on messages without a destination
- **THEN** the session's next prompt lists them all, those listed before that projection too, with the
  count of other sessions' messages

### Requirement: What a session holds is known or delivered again

The hook SHALL keep, for each session and agent, what the session was told of its record, and SHALL
clear it at every session start before anything else can fail. On a prompt of a session for which
nothing readable is kept, or what is kept names another record, it SHALL deliver the projection. What
cannot be brought up to date SHALL be dropped.

#### Scenario: A start that delivered nothing

- **WHEN** a session is compacted while the configuration is broken, the record has expired or the
  projection fails, and the cause is gone at the next prompt
- **THEN** that prompt brings the projection

#### Scenario: Two agents with one session id

- **WHEN** Claude Code and Codex sessions share an id
- **THEN** each receives the projection on its own first prompt

### Requirement: A later prompt states trouble with the ledgers

A later prompt SHALL say that the session's last update failed, ran past its time limit or cannot be read,
or that a turn ended without one, each time until an update succeeds; and SHALL say what is left to read
when that changed. Where the client's criteria name the entry that ends a turn, a turn counts as ended only
when the session's record holds that entry after the previous prompt; for other clients every prompt counts
as following an ended turn.

#### Scenario: A failed update

- **WHEN** the session's last ledger update failed
- **THEN** each prompt says so until an update succeeds

#### Scenario: A turn whose end stored nothing

- **WHEN** no update ran after the session's previous prompt
- **THEN** the prompt says that no update ran in this session since, and that what was said may not be stored

#### Scenario: A message that arrives during a turn

- **WHEN** a Claude Code prompt arrives while the turn of the previous prompt still runs
- **THEN** nothing is said of the ledgers

### Requirement: A Hermes conversation has the directory its store states

The Hermes hook SHALL take a conversation's working directory from the client's session store, because
the client runs the hooks of all conversations in one process and states that process's directory. The
payload's directory SHALL count only when there is no store, no such column or no row for the session.

#### Scenario: A payload that names the client's own directory

- **WHEN** the store states a directory inside a record's scope and the payload names the client's own
- **THEN** the hook serves the session, the projection selects the items of the stored directory, and the
  end of the turn stores the session's words

#### Scenario: A session without a directory

- **WHEN** the store holds the session's row and states no directory, as for a messaging channel
- **THEN** only a record that names the session and declares no scope, or that names its chat, serves it; when
  there is none and a record declares a scope or a chat, the first turn says that no directory is known and
  nothing said is stored

#### Scenario: No row or no store

- **WHEN** there is no store, or it has no such column or holds no row for the session
- **THEN** the payload's directory decides

#### Scenario: A store that cannot be read

- **WHEN** the store is there and is locked, damaged or holds a value that is not text
- **THEN** a record that names the session and declares no scope still serves it; otherwise, when a record
  declares a scope, the turn begins with a line naming the failure and nothing is projected

### Requirement: A turn that did not end well is stored too

The hooks SHALL update the ledgers at the end of a turn whichever way it ended, on every event by which the
client states one: for Claude Code `Stop`, `StopFailure` and `Interrupt`, for Codex `Stop` and `Interrupt`,
for Hermes `post_llm_call` and `on_session_end`. A second event of one turn SHALL store nothing twice.

#### Scenario: A turn that ends in an API error

- **WHEN** Claude Code runs `StopFailure` for a served session
- **THEN** what the person typed in the turn is stored, and the hook prints nothing

#### Scenario: A turn that the person interrupts

- **WHEN** Claude Code or Codex runs `Interrupt` for a served session
- **THEN** what the person typed in the turn is stored, and the hook prints nothing

#### Scenario: A Hermes turn without an answer

- **WHEN** Hermes runs `on_session_end` after a turn for which it did not run `post_llm_call`
- **THEN** what the person typed in the turn is stored

#### Scenario: A Hermes turn that was stored already

- **WHEN** Hermes runs `on_session_end` after `post_llm_call` of the same turn stored its words
- **THEN** each message of the turn is stored once

#### Scenario: The mark of an interruption

- **WHEN** the client writes into the session's record that a turn was interrupted, as a message of the user's
  role
- **THEN** the mark is left out and the messages around it are stored

#### Scenario: A message right after an interruption

- **WHEN** a prompt arrives while the update of the interrupted turn is within its time limit
- **THEN** the prompt says nothing of it, and a later prompt says that it did not finish if it did not

### Requirement: The Hermes hook serves a named private chat

For a session to which the store states no directory, the Hermes hook SHALL serve the record in
force that names its chat, when the chat is a private one on a channel the criteria list: the
store states `dm` and the person's id as the chat's. The projection SHALL select items by
applicability, directory and prompt as any projection does: those that apply everywhere, those
whose pattern meets a path the message names, and every item in force when the message states
no path.

#### Scenario: A named private chat

- **WHEN** a turn begins and ends in a private chat that a record names
- **THEN** the projection is put in front of the model, and what the person typed is stored

#### Scenario: A new session of the chat

- **WHEN** the chat goes on under another session id
- **THEN** it is served as before

#### Scenario: Items of a project

- **WHEN** the record holds items that apply to a project alone and the message names no path
- **THEN** the projection shows them, as it shows every item in force

#### Scenario: A path named in the message

- **WHEN** the record holds an item that applies to a project and the message names a path inside
  its pattern
- **THEN** the projection shows the item

#### Scenario: Another chat or a group

- **WHEN** the session belongs to a chat that no record names, or to a group that a record names
- **THEN** it is not served, and nothing of it is stored

#### Scenario: A configuration that cannot be used

- **WHEN** the configuration holds a fault and a turn begins in any Hermes conversation
- **THEN** the line there says that no record is projected, and names neither the fault, the file, a chat nor
  a command
