## Why

The independent review of `close-eleventh-followup-review` (diff `683b750..2c7368b`, report at
`build/evidence/close-eleventh-followup-review/review.md`) found no Critical or Important defect
and two Minor: `record.word_key` and `record._words_same` still restate the words-kind rule
instead of calling `rows.is_words`, and the docstring of `_link_target` says "not preceded by a
backslash" where the code treats an escaped backslash as escaped.

## What Changes

- `record/record.py`: `word_key` and `_words_same` call `rows.is_words`.
- `record/paths.py`: `_link_target`'s docstring says "not escaped by a backslash".

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

Source under `src/symphron/record`, within each file's 500-code-line limit; no behavior changes.
