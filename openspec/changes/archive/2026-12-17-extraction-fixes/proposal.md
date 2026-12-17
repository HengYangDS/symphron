## Why

The 2026-12-17 review found defects in the extraction path and its criteria. A Codex log read from
a place cannot pair a completed item across reads because the place drops the item's text, a stale
item blocks its turn and a copied record after an earlier read escapes the guard. A Hermes read
returns a new copy of an already-returned message again, checks its deadline only after fetching
every row, binds one SQL parameter per message uid without a bound, and reads sessions and
messages in separate snapshots. A Claude Code form call stays in the carried state after it is
answered or refused, and a run of question marks splits one question into two. The record view
never splits a Chinese sentence at its full stop. The criteria disagree with the code and the
specification: `redacted_thinking` is not listed as unshown, `peer` is both relayed and generated,
the output tags of commands and shells are missing, a heading comment is misplaced, the Codex
checked versions are never read, and the question-control field names are validated from the
criteria but read by hard-coded name.

## What Changes

- A Codex place carries each completed item's identifier, time and a SHA-256 fingerprint of its
  text, never the text. Pairing searches a turn's waiting items for the message's fingerprint and
  takes the first match. A message returned without its item leaves its fingerprint in the place;
  an item that arrives later for that message is matched to it and dropped, and an item whose
  text differs from the waiting message stops the run. A copied record after a message returned in
  an earlier read still stops the run.
- A Hermes continued read does not return a new copy of a message whose copy was already returned
  in that session; it counts the new copy as another stored copy. The row query is read one row at
  a time and stops at a message boundary once the deadline passes, with the left-over count from a
  count query. The copies query binds the uids in bounded chunks, and a SQLite error is turned into
  `UnknownFormat`. Sessions, rows and copies are read in one transaction.
- A Claude Code form call is removed from the carried state once its answer or its tool result is
  handled, and a form call without an id stops the run. A run of question marks is one piece.
- The record view splits a reading at a Chinese full stop without requiring a following space.
- The criteria list `redacted_thinking` as an unshown block, move the origin heading above
  `[origin]`, remove `peer` from the generated turn origins, and list the command and shell output
  tags. The Codex walk reads the client version from each session header and counts an
  `unchecked_version` outside `checked_versions`. The question-control fields are named by role in
  the criteria and read by those names.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `extraction`: a Codex place carries a fingerprint of a completed item's text instead of nothing,
  carries the fingerprint of a message waiting for its item, and a Codex session header's client
  version outside `checked_versions` is counted.

## Impact

- `src/symphron/extraction/extract_codex.py`, `extract_hermes.py`, `extract.py`, `questions.py`,
  `extraction.py`, `src/symphron/record/view.py`, `src/symphron/criteria/claude-code.toml` and
  `codex.toml`, with tests in `tests/` and the `extraction` specification delta.
