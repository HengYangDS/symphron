## ADDED Requirements

### Requirement: The Claude Code hook proposes a reading when a judge is configured

When the configuration names a judge sidecar and a Claude Code turn ends, the hook SHALL, after
the ledgers are updated, judge the latest stored message the person sent in the served session.
The answer SHALL be appended to a proposals ledger beside the ledgers, never to the words,
question or reading ledgers or the body. Without a judge the hook SHALL write nothing.

#### Scenario: A turn ends without a stored person message
- **WHEN** `Stop` runs and the update stored no message whose source is the person's own or a
  control reply
- **THEN** the sidecar is not run and no proposal entry is written

### Requirement: An abstention is stored in place of a failed answer

The judge wait SHALL not exceed the update's remaining time. Every failure SHALL be stored as an
abstention naming its reason without blocking the turn. An agreement answer SHALL be stored only
when the record's agree list matches the whole message and a restatement is stored.

#### Scenario: A turn ends with a judge configured

- **WHEN** `Stop` runs for a served session whose configuration names a judge sidecar, and the
  update stores a message the person typed
- **THEN** the hook runs the sidecar once for the latest such message, appends one proposal
  entry to the proposals ledger beside the record's ledgers, leaves the words, question and
  reading ledgers and the body as they were, and prints nothing

#### Scenario: No judge is configured

- **WHEN** `Stop` runs and the configuration names no judge sidecar
- **THEN** the hook writes no proposals ledger and no proposal entry

#### Scenario: Only messages that are not the person's

- **WHEN** `Stop` runs and the update stored only relayed or pending messages
- **THEN** the sidecar is not run and no proposal entry is written

#### Scenario: The sidecar cannot be run

- **WHEN** the configured command is missing or cannot be started, exits with an error, or writes
  output that is not a JSON object
- **THEN** an abstention entry naming the reason is appended, the hook exits successfully, and
  the update's status stays successful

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
- **THEN** no second entry is stored for that message

#### Scenario: An agreement answer

- **WHEN** the sidecar answers `confirm`, `reject` or `no_change` for a message whose whole text
  does not match the record's agree list, or when no restatement is recorded for the session
- **THEN** the stored answer is `ambiguous` with a reason that the agreement is not on the
  record's evidence

### Requirement: The proposals ledger is listed for the person

`symphron proposals` SHALL read the proposals beside the ledgers of each record in force, or of
the record named by `--record`, and SHALL print one card per proposal with its message text, one
line per abstention with its reason, and a count of `unrelated` answers. It SHALL read only.

#### Scenario: Proposals were stored

- **WHEN** `symphron proposals` runs for records whose proposals ledger holds entries
- **THEN** it prints each proposal's kind, reading, confidence and evidence with the message it
  judged, each abstention's reason, and the count of `unrelated` answers, and exits 0

#### Scenario: A named record and a limit

- **WHEN** `symphron proposals --record NAME --limit N` runs
- **THEN** it lists only that record's proposals and at most `N` cards

#### Scenario: No proposals yet

- **WHEN** no record has a proposals ledger
- **THEN** it prints one line saying no proposal has been stored and exits 0
