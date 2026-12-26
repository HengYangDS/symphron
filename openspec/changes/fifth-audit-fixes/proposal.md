## Why

A fifth audit of 0.10.6 on 2026-12-26 read every source module in five parts and reported 56
findings (9 Must fix, 25 Should fix, 22 Nice to have). Each has a concrete input or state and a
wrong result: `wrap` loops forever on a tab; `destination list` slices before ordering across
records; a same-key Claude Code record with different content is not refused; a Hermes deadline
read drops a message; a drifted uninstall removes a pre-existing empty hook event; a NUL in a
field value crashes `record status`; a held file with a non-list `shown` sticks the projection;
and so on through the screen, record, delivery, install and extraction layers.

## What Changes

- Command line and screen: `wrap` terminates and keeps width with tabs; `destination list` orders
  across records before applying `--limit`; destination commands catch `LedgerBusy`; empty flag
  values and `--limit` spellings are validated uniformly; `--json` is not moved past a value;
  emoji ZWJ and variation selectors count zero; human log records stay on one line.
- View and reading: `local_stamp` and `local_time` handle extreme and non-padded stamps; colon
  fields read full-width parentheses and colon; labels that look like bold markup are refused;
  continuation lines of every field are kept; a NUL body value is refused and `ValueError` is
  caught; `_sentence` handles more endings and the cut marker; `_prompt_paths` splits on
  punctuation; `document` checks reserved keys for refused results; `read_record` catches a
  `RuntimeError` from an unavailable home.
- Record core and delivery: a NUL in field labels or values is refused; `held()` validates
  `shown` and `unread`; a same-second control reply blocks a typed confirmation; the
  replacement projection resets held; `compute` skips non-reading rows; a partly marked
  restatement is not bound; `QUESTION_ROW` validates kind, control and call id; head `lines`
  refuses booleans and negatives; absolute `Plan` paths stay in the root; import rollback
  replaces the body; init refuses any existing ledger file; own word rows are validated;
  question store rollback and status failure keep their state; destination marks are written
  safely; `forget` failure does not leave a stale held file.
- Install: a drifted uninstall keeps pre-existing empty hook event keys; a Hermes root that is
  not a mapping is refused; legal YAML quoting and nested fields are read; state-directory
  errors become report failures; permission errors are not reported absent; a stale entry still
  reports the missing record hint; trust checks the deadline on every line; an unreleased run
  sets waiting; resolved parent folders are recorded.
- Extraction: a same `(uuid, timestamp)` record with different content is refused; a Hermes
  deadline read does not look at unread copies and checks their roles; left-out rows do not
  enter `prior`; a user record must have role `user`; a relayed message needs a string sender;
  a blank clarify answer counts as unanswered; the replay fast path waits for an unfinished
  replay; form answers must name asked questions; a deadline at EOF reports the end.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Each fix brings the code to what the accepted specification already states.

## Impact

Source modules under `src/symphron/` in `cli.py`, `screen`, `record`, `delivery`, `install`,
`extraction`, and their tests; no command, output format for valid inputs, ledger format or
setting changes meaning.
