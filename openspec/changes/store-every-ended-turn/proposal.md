## Why

The ledgers are updated by the hook a client runs when a turn ends well. A turn that ends in an error or
is interrupted runs another hook, and Symphron answers none of those. What the person typed in such a
turn is stored only when the conversation goes on; one that ends there keeps it out for good. Three
conversations on one host were found that way: each had received the projection, each ended in an API
error, and four or five of the person's messages stood in no ledger.

## What Changes

- Claude Code: `StopFailure` and `Interrupt` run the same update as `Stop`.
- Codex: `Interrupt` runs the same update as `Stop`.
- Hermes: `on_session_end`, which it runs at the end of every turn however it ended, runs the update too.
- The marks that Codex and Claude Code write into a session's record when a turn is interrupted are left
  out: Codex's stopped the read, Claude Code's was stored as a pending word.
- A prompt says that an update has not finished only when it is older than the time it is given.
- `symphron install` writes the four entries and `--check` reports them.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `delivery`: which ends of a turn store its words, and when an unfinished update is told.
- `install`: Hermes's third entry.

## Impact

- `install.py`, `hook.py`, `session_state.py`, two criteria files, their tests, both guides and
  `CHANGELOG.md`.
- After upgrading, run `symphron install --apply`. Codex and Hermes ask the person once to trust the new
  entry; until then these turns are stored as before.
