## Why

A whole-repository audit found five places where symphron either hides a failure or repeats work
on every event. A proposal that cannot be written to its ledger disappears while the session
status still says the update succeeded. Every prompt reads and re-hashes the whole words ledger
more than once, and every turn end reads it twice, so each event grows with the ledger. The
bounded JSON read walks every character in Python before the parser runs. The proposals command
builds the words index the review path already builds. A stale Codex "delivery check" plugin
under `adapters/codex` still ships a path that names events and never projects the record.

## What Changes

- A proposal or abstention that cannot be appended to `proposals.jsonl` is recorded in the
  session's status, and the next projection states that the judge's proposal was not stored and
  why. A repeated entry for a message that already has one is not a failure and keeps the first
  entry.
- One projection reads the words ledger once and hands the parsed entries to quote verification,
  the agreement state and the accepted-card count. Storing a turn's words reuses the ledger read
  it already made while the head still pins it.
- The nesting check before a JSON read skips whole strings with one compiled pattern instead of
  walking each character; the depth limit, the error type and the decisions stay the same.
- `symphron proposals` reuses the review path's words index.
- Removed: the Codex delivery-check plugin (`adapters/codex`, `.agents/plugins/marketplace.json`)
  and its test. `symphron install` stays the one Codex delivery path.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `delivery`: a judge proposal that cannot be stored is named by the next projection instead of
  being dropped silently.

## Impact

- Code: `src/symphron/delivery/judge.py`, `src/symphron/delivery/hook.py`,
  `src/symphron/delivery/review.py`, `src/symphron/record/record.py`,
  `src/symphron/record/state.py`, `src/symphron/record/view.py`,
  `src/symphron/reading/__init__.py`, `src/symphron/cli.py`, `CHANGELOG.md`.
- Removed: `adapters/codex/`, `.agents/plugins/marketplace.json`,
  `tests/test_codex_delivery_hook.py`; `.config/checks/coverage/coverage.toml` drops the
  `adapters` source.
- No new dependency, no configuration change, no ledger or record format change.
