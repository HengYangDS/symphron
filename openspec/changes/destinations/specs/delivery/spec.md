## ADDED Requirements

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

## REMOVED Requirements

### Requirement: The Claude Code hook proposes a reading when a judge is configured

**Reason**: Destinations replace the judge sidecar: the acknowledgement rule and the agent's
destination command now decide where each message goes, without an external model call.

**Migration**: Messages the hook used to propose are listed by `symphron destination list` and
given a destination with `symphron destination set`. Existing `proposals.jsonl` files stay on
disk and are no longer read.

### Requirement: An abstention is stored in place of a failed answer

**Reason**: The proposals ledger and the judge sidecar are removed.

**Migration**: None needed; existing `proposals.jsonl` files stay on disk untouched.

### Requirement: The proposals ledger is listed for the person

**Reason**: The `proposals` command is removed with the proposals ledger.

**Migration**: The destination commands list the messages that still need a destination.

### Requirement: The judge's context is found from the end of the session record

**Reason**: The judge and its context reader are removed.

**Migration**: None needed.

### Requirement: The person reviews the judge's proposals in the terminal

**Reason**: Review cards are removed; the agent's destination command replaces them.

**Migration**: Existing `reviews.jsonl` files stay on disk untouched.

### Requirement: A review judges again what the hook could not answer in time

**Reason**: The review and judge sidecar are removed.

**Migration**: None needed.

### Requirement: The review measures are printed

**Reason**: The `proposals --stats` command is removed with the reviews ledger.

**Migration**: Existing `reviews.jsonl` files stay on disk untouched.

### Requirement: Accepted cards not yet in the body are listed and counted for the agent

**Reason**: The projection's undestined-message section replaces the accepted-cards line.

**Migration**: Messages whose cards were accepted are listed by `symphron destination list`
until an item is quoted and a destination points the message at it.

### Requirement: A proposal that cannot be stored is recorded in the session status

**Reason**: Proposals are no longer stored; a destination rule failure is recorded in the
session status instead.

**Migration**: None needed.
