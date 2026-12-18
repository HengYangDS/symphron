## MODIFIED Requirements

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
