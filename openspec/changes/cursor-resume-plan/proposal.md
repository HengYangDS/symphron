## Why

`read_claude_code` decides where an incremental read starts inside a single loop: it tracks the
cursor's offset, the stored boundary and the replay progress together, builds two
`ClaudeCodeRecord` walkers, and switches to the second one mid-file. It reads migration rules
from dict-key presence (`"seen" not in start.state`, `"state" in kept`), and
`ClaudeCodeRecord` keeps the open offer as a positional 5-tuple read by index across its own
methods. Resume and replay decisions cannot be tested without writing JSONL files and
hand-building cursor dicts.

## What Changes

- `Cursor.resume(path, size)` returns a plain `Resume` plan: the byte to start at, the replay
  boundary, and the state each walker starts with, and builds the next cursor from a finished or
  unfinished read. The loop in `read_claude_code` reads lines from one known start and feeds a
  replay walker only up to the boundary.
- `ClaudeCodeRecord.from_state` is the only way to build a walker from saved state; the cursor's
  saved state shape is read by `ClaudeCodeRecord.kept_state` and `has_marks`.
- The open offer is an `Offered` value with named fields, converted to and from its stored list
  in one place.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The cursor shape kept on disk and the read results stay the same.

## Impact

`src/symphron/extraction/incremental.py`, `src/symphron/extraction/claude_code.py` and the
incremental and walker tests.
