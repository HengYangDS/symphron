## Why

The delivery hook gives each read of a session record half the time left in the update, so what the
read finds can still be stored before the hook's limit. Nothing tests that share: giving the Hermes
and Codex reads the whole budget leaves every test passing, although that is the stall the
`cheap-updates` review blocked on. The rule is also written three times in
`src/symphron/delivery/hook.py`, once per agent.

## What Changes

- Tests for the Claude Code, Hermes and Codex hooks that fail when a read is given anything but
  half the time left in its update.
- One helper in `hook.py` computes a read's deadline; the three reads call it.
- The Hermes and Codex reads now measure the time left after the read's place is loaded rather
  than before, as the Claude Code read already did, so each ends earlier by half the time that load
  took. No requirement, version or changelog entry changes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The share is how the hook meets the existing requirement that an update reaching its time
limit keeps what it stored; this change tests it and does not change it.

## Impact

- `src/symphron/delivery/hook.py` and the three hook test files, with one shared test helper.
