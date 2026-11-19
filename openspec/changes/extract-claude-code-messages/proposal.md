## Why

Everything else in the product rests on knowing which messages in a session record are the person's own. A Claude Code session record mixes typed messages with messages relayed from other sessions, background notifications, scheduled prompts, summaries and command output, all in the same user channel. Text patterns cannot tell a relayed message from a typed one; the record's own origin field can.

## What Changes

- Add extraction of a Claude Code session record into messages sorted by who sent them: the person's own words, relayed messages, control replies and messages whose origin cannot be shown. Generated records are left out and counted.
- Keep each recorded message verbatim with a hash and where it came from.
- Record a reply to a question control together with the question it answers.
- Stop on structure the criteria do not know, and report counts and unreadable lines.
- Keep the criteria for the record format as data with the client versions they were checked against.

## Capabilities

### New Capabilities

- `extraction`: reads an agent's session record and returns its messages sorted by origin, verbatim, with provenance.

### Modified Capabilities

None.

## Impact

New package `consensus_record` with one module and one criteria file; tests with invented fixtures. No dependency, no command yet, nothing installed into any agent.

Out of scope for this change: Codex and Hermes records, redaction of secrets, the log of questions asked, the trial run at start-up, and writing anything to the record.
