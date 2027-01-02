## Why

The independent review of `close-eleventh-audit-review-notes` (diff `d909edf..e85ff5b`,
report at `build/evidence/close-eleventh-audit-review-notes/review.md`) found no Critical or
Important defect and three Minor: four filters still admit a words row without `kind` although
`WORDS_ROW` now requires it; `_link_target` counts an escaped parenthesis and ignores a
`<...>` link destination; and one test computes its `sha256` by hand instead of through
`rows.text_hash`.

## What Changes

- `record/state.py`, `record/destinations.py`, `record/view.py`: the four filters accept only
  rows whose kind is `words`.
- `record/paths.py`: `_link_target` skips backslash-escaped parentheses (and unescapes them in
  the target) and takes a `<...>` destination as one span.
- `tests/test_eleventh_audit_record.py`: the fixture uses `rows.text_hash`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

Source and tests under `src/symphron/record` and `tests/`, within each file's 500-code-line
limit.
