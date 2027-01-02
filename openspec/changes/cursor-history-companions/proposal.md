## Why

The cursor JSON of a Codex log and of a Hermes store still carries the history sets the
extraction checks on every read: Codex's `message_ids`, `item_ids` and `triggers`, and Hermes's
`said`. Each update rewrites the whole set, so the write grows with the history. Claude Code's
`seen` marks already moved to an append-only companion file beside the cursor; the other two
agents follow the same rule.

## What Changes

- `extraction/incremental.py`: one companion-file reader and appender shared by the agents, and
  `read_codex`/`read_hermes` take the companion path and return the entries to append.
- `extraction/extract_codex.py`: `message_ids`, `item_ids` and `triggers` move out of the place
  JSON into the companion file; a place written before the move seeds the companion file once.
- `extraction/extract_hermes.py`: `said` moves out of the place JSON into the companion file; a
  place written before the move seeds the companion file once.
- `delivery/sources.py`: the Codex and Hermes sources pass the companion path and append the
  returned entries after the words are stored.
- `openspec/specs/extraction/spec.md`: the place requirement says where the history sets live.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `extraction`: the history sets of a Codex log and a Hermes store live in an append-only
  companion file beside the place.

## Impact

Source, tests and the extraction spec.
