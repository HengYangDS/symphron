## Why

A seventh audit of cf1ac8f read every source module in five parts and reported 36 findings
(5 Must, 17 Should, 14 Nice). Each has a concrete input or state and a wrong result: a
destination listing that crashes on a zone-less timestamp; an unterminated Hermes quote that
appends a duplicate hook entry; a skill file left on disk after a refused apply; a list-valued
`message_id` that crashes `record status`; Codex completed items out of order that stop a
read; a UTF-16 budget subtraction that drops half the items; a run-state timeout that ignores
the update limit; and so on through extraction, delivery, install, the record and the view.

## What Changes

- Record core: validate `message_id` before the withdrawal set lookup; refuse kindless item
  rows; reject line breaks and labels that do not read back in item fields; validate the
  full reading row in `latest_readings`; remove the unreachable registry check and the unused
  `Ledgers.withdrawn`; refuse inline `record` TOML layout or teach `extend` it.
- Record view and items: pass `StateFault` to `moment`; stage the body before creating
  `items.jsonl`; treat an unusable `cwd` as absent in `scoped`; reuse `validate.writer` for
  destination writers; keep backups when the commit state cannot be read; emit `item read`
  output after the append; remove the unused `body_path` parameter and dead `BodyFault`
  except; refuse repeated non-grammar labels; track the fence character; add focused tests.
- CLI, screen, reading and delivery: fit the context budget by scaling it rather than
  subtracting UTF-16 excess; use `update_limit()` in `_may_still_run`; correct the delivery
  spec's Codex hook wording; give control characters zero width and escape them on output.
- Install: refuse an unterminated Hermes scalar; forget a skill only when its write failed;
  report `unreadable` entries when `stat` faults; remove an empty run root; refuse stray
  fields under a Hermes item; keep the carrier's line ending when adding a block; record
  exact entries for uninstall; align the install spec with the absent-agent behavior.
- Extraction: accept out-of-order completed Codex items by text hash; compare `sent_before`
  with `<=`; compute Hermes standing across all copies; share `_sessions` validation and the
  message count with extraction in `hermes_chats`; append the left-out suffix after the
  leave-out checks; validate the Codex fork parent as a string.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Every change corrects behavior the existing record, delivery, install and extraction
requirements already state, except the two spec wordings corrected to match accepted behavior.

## Impact

Source and tests under `src/symphron/{record,delivery,install,extraction,screen,reading}`,
`openspec/specs/{install,delivery}/spec.md` and `tests/`, within each file's 500-code-line
limit.
