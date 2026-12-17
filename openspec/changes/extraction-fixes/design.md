# Design

## Context

`extraction/` reads Claude Code session records, Codex logs and Hermes stores, and
`record/view.py` projects a record body. Each agent's criteria live in `src/symphron/criteria/`
as data. The 2026-12-17 plan (W2.1–W2.10) lists the defects this change fixes.

## Goals / Non-Goals

**Goals:**

- Every defect of W2 is fixed at its root, with a regression test that fails before the fix.

**Non-Goals:**

- No change to the public message, read or projection shapes, except the Codex place's carried
  state, whose contract the specification delta states.
- The W4 record and delivery findings and the W5 docs findings stay out.

## Decisions

- **A Codex completed item in the place is `{id, timestamp, sha256}`.** The fingerprint is the
  SHA-256 of the item's joined text, so pairing works across reads without putting the text in the
  cursor. An item from an older place that still holds `text` is reduced to its fingerprint; an
  item with neither is dropped. Pairing searches the turn's waiting items for the first item with
  the message's fingerprint, not only the first item, so a stale item no longer blocks its turn
  and messages pair with items by text, not by position.
- **A message returned without its item records its fingerprint in `awaiting[turn]`.** When an
  item arrives in a later read for a turn with a waiting message, it is compared with the oldest
  waiting fingerprint: an equal fingerprint drops the item (the message was already returned and
  is never rewritten), a different one stops the run with the item named, as a whole read does for
  a text that differs. A stale item carried in `completed` does not stop a message that is still
  waiting for its own item. The order of messages and items inside one read is still matched as
  before: all messages of the read are paired against the items collected in the read and carried
  in. An item with no waiting message waits in `completed` for a later message. The chunk-dependent
  id of a message whose item arrives in a later read stays as the specification states: the message
  was returned before its item existed.
- **A copied record after a message returned in an earlier read still stops the run.** The walk
  keeps the id of the last non-copied message in the place (`last_said`), and the guard checks the
  messages of this read or that id.
- **A Hermes continued read skips a group whose holder is the session read and whose uid already
  has a row of that session at or before the place.** `read_hermes` takes that set from the store's
  rows of the uid read for the copies, including rows the client has since marked observed, summary
  or without text, so such a row still counts as returned. A new standing or taken-back row of the
  same message is left out as another stored copy and the message is not returned again.
- **The Hermes row query streams the cursor.** Rows are taken one at a time and the deadline is
  checked before taking a row whose message uid differs from the previous one, so the read stops
  where the time is spent; the left-over count comes from one `COUNT(*)` over the same range. The
  copies query chunks the chain (500 sessions at a time) and the uids (at most 999 less the session
  chunk), so every query binds at most 999 values, and merges the rows by id.
  `_stops_on_an_unexpected_shape` also converts `sqlite3.Error` to `UnknownFormat`. Both reads run
  `BEGIN` before their first statement so sessions, rows and copies share one snapshot; a
  read-only connection can open a read transaction.
- **A Claude Code form call leaves `asked` when its answer or its tool result is handled.** The
  form branch removes the call it answers, and a non-form tool result removes any call it names.
  A form call whose id is not a non-empty string stops the run, so a `None` key never enters the
  state.
- **A run of question marks is one sentence piece.** The sentence pattern consumes `[?？]+`, so
  `"Ship it??"` stays one question and a marker after it binds to it.
- **The record view splits at `。` without a space.** The reading is cut after a `。` (and any
  closing quote or bracket that follows it), or after an ASCII `.` followed by whitespace,
  whichever comes first; a `。` that ends the text or is followed only by a closing mark does not
  cut it.
- **Criteria truth.** `redacted_thinking` joins `unshown_blocks`. The origin heading moves above
  `[origin]`. `peer` leaves `generated_turn_origins`, so a record with only `turnOrigin = "peer"`
  falls to pending with no origin stated instead of being dropped as generated; a record with
  `origin.kind = "peer"` stays relayed with its sender. The prefix list gains `<bash-stdout>`,
  `<bash-stderr>`, `<local-command-stderr>` and `<command-message>`; these tags come from the
  client's transcript format and were not re-checked against a real record in this change. The
  Codex walk reads the session header's `cli_version` against `checked_versions` and counts one
  `unchecked_version` per header outside the list, as the specification states. The
  question-control fields become `call_field`, `question_field` and `answer_field`, read by name.

## Risks / Trade-offs

- A Codex place now carries a SHA-256 fingerprint of a completed item's text and of a message
  awaiting its item. A fingerprint is not reversible and reveals no text, but it lets a guess of
  the text be checked; the place already lives in the same local cursor directory as the ledger's
  hashes.
- The added output prefix tags are unverified against real records; a tag the client never writes
  costs nothing, while a missing tag would return command output as a message.
- A Hermes read whose copy query is slow is still bounded only by the row stream; the deadline is
  checked where rows are read.

## Verification

- `tests/test_extract_codex_place.py`: pairing across reads, a stale item not blocking its turn,
  the fingerprint with no text in the place, an item arriving after its message being dropped, a
  differing text stopping the read, and the copied-record guard across reads.
- `tests/test_extract_hermes_place.py`: a new copy of an already-returned message not returned
  again; a read that stops at the deadline on a streamed query; a store that is not a database
  stopping with `UnknownFormat`; a read seeing one snapshot.
- `tests/test_extract_claude_code.py`: an answered form call leaving the state, a later record
  naming it left out, and a form call without an id stopping the run.
- `tests/test_questions.py`: `"Ship it??"` as one question, `redacted_thinking` unshown.
- `tests/test_view.py`: a Chinese reading cut at its first full stop.
- `tests/test_extract_claude_code.py`, `tests/test_extract_codex.py`,
  `tests/test_extract_codex_thread.py`: `turnOrigin = "peer"` pending, the new prefixes left out,
  the Codex client version counted.
