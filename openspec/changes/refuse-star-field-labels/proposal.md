## Why

The independent review of `close-field-label-review-notes` found two minor notes: a label
containing `*` (e.g. `**Words**`) is accepted when reading the items ledger, and rendering it
gives a line `parse_body` reads as `Words` or refuses; and the archived `proposal.md` Impact
omits `tests/test_item_safety.py`, while the `design.md` wording says `of` where the code cuts
at the spaced `" of "`.

## What Changes

- `items._item_rules` refuses a field label containing `*`, as `label_reads_back` did; no valid
  stored label contains it.
- The archived `close-field-label-review-notes` proposal lists `tests/test_item_safety.py` in
  its Impact, and its design wording matches the code (`of`).
- Tests cover the starred label on read.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

`src/symphron/record/items.py`, `tests/test_seventh_audit_record.py`, and the archived
`openspec/changes/archive/2026-12-30-close-field-label-review-notes/{proposal,design}.md`.
