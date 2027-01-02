## Why

The independent review of `close-eleventh-audit-review-followup` (diff `e85ff5b..683b750`,
report at `build/evidence/close-eleventh-audit-review-followup/review.md`) found no Critical or
Important defect and three Minor: the unclosed fallback of `_link_target` returns the raw slice
without unescaping, contrary to its docstring; the `<...>` destination ends at a `>` escaped
with a backslash; and the rule "a words row has `kind == "words"`" is repeated in four filters
beside `rows.py`.

## What Changes

- `record/paths.py`: `_link_target` returns the unescaped text when no `)` closes the target
  and ends a `<...>` destination at the first `>` not escaped with a backslash.
- `record/rows.py`: a new `is_words(row)` predicate beside `_words_row`.
- `record/state.py`, `record/view.py`, `record/destinations.py`: the four filters call it.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

Source and tests under `src/symphron/record` and `tests/`, within each file's 500-code-line
limit.
