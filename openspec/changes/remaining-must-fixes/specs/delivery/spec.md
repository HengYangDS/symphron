## MODIFIED Requirements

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

The judge wait SHALL not exceed the update's remaining time. Every failure SHALL be stored as an
abstention naming its reason without blocking the turn. An agreement answer SHALL be stored only
when the record's agree list matches the whole message and a restatement is stored.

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
- **THEN** the sidecar is stopped, an abstention entry naming the deadline is appended, and the
  hook exits successfully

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
