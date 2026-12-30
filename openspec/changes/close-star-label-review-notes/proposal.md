## Why

The independent review of `refuse-star-field-labels` found no defects and two minor notes: the
archived change's `design.md` says `adopt` and `parse_fields` already cannot produce starred
labels, which is inaccurate for plain single-star labels (`parse_body` accepts `*Words*`, and
`adopt` stored it until the new `checked` refusal); and the test covers only bold starred labels.

## What Changes

- The archived `refuse-star-field-labels` `design.md` states that the new refusal also covers
  `adopt` of a legacy body with a plain starred label.
- `tests/test_seventh_audit_record.py` also exercises plain single-star (`*Words*`, `Note*`) and
  mid-label (`a*b`) cases.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

`tests/test_seventh_audit_record.py` and the archived
`openspec/changes/archive/2026-12-30-refuse-star-field-labels/design.md`.
