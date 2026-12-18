# Proposal: coverage-sweep

## Why

The 2026-12-17 audit plan's W6.2 listed untested branches and spec scenarios. The
test-truth Change (2026-12-18) closed the two must-fix items and deferred the rest
(T-S7–T-S16, T-N17–T-N20). Those branches are reachable from malformed client input,
deadlines and configuration faults; a regression there would pass the suite unnoticed.

## What Changes

Add failing-first tests for the deferred branches, written from the spec scenarios and
checked against the current code:

- Hermes extraction: a control row the client marked as left out; malformed clarify
  payloads; a branch cycle.
- Claude Code questions: a record waiting on two control calls; a question store stopped
  at its deadline.
- Record secrets: a question store whose scanner cannot run; `redacted_matches` edges.
- Codex hook: an unreadable transcript line.
- Review measures: waiting abstentions; the median of an even count.
- Record configuration: validation faults without a test.
- Judge: a non-object answer from the sidecar; a deadline already past before the judge
  runs.
- Install: the block helpers on a non-empty file; the human-readable `--apply` and
  `--uninstall` output; registry CLI error paths.

No source behavior changes unless a new test exposes a defect; such a defect is recorded
and fixed in its own Change.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None: the tests cover accepted behavior, so no specification changes.

## Impact

`tests/` only.
