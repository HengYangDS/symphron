## Why

Hermes keeps its sessions in a SQLite store. A row there says which session a message belongs to and how that session started, and it marks what the client produced itself (a compaction summary, a model switch, a hidden row). Nothing on a row says who typed it. So a Hermes message can be kept verbatim and sorted away from generated rows, and it stays origin pending until the person says it was theirs.

## What Changes

- Add extraction of a Hermes session store into messages, read-only.
- Every user message is returned as origin pending, with the session's source as a clue. Rows the client produced itself are left out and counted. A message archived by a compaction is still returned; a message the person took back (rewind, edit, retry) is returned and says so.
- A source, a display kind or a store layout the criteria do not know stops the run.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `extraction`: adds how a Hermes session store is sorted.

## Impact

New criteria file `criteria/hermes.toml` and function `extract_hermes`; the store is opened read-only through the standard library's `sqlite3`.

Out of scope: replies given through Hermes's question control and the questions the agent asked (none exists in the store this was checked against; both come with the question log), and deduplication across forked sessions.
