## Why

A Claude Code update runs as a hook process the client may kill when the session is archived or
torn down mid-turn. The update writes its status `running` first and its cursor only after the
words are stored, so an update killed while reading the first bytes leaves no cursor: later
updates of the record never read that session again, and the words typed since its start stay
out of the ledger. On 2026-12-27 an archived fork (b0db05f8) lost two words this way.

## What Changes

- `symphron.delivery.sources.ClaudeCodeSource.update`: before a read of a session record that has
  no cursor yet begins, write a cursor at offset 0 for it, so a later update of the record resumes
  the read from the start.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

`src/symphron/delivery/sources.py` and its tests only.
