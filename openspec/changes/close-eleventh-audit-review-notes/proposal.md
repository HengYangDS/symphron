## Why

The independent review of `eleventh-audit-fixes` (diff `1c16629..d909edf`, report at
`build/evidence/eleventh-audit-fixes/review.md`) found no Critical or Important defect and eight
Minor: `_lines` drops the last character of a final line without a line break; the new
markdown-link extraction truncates a target holding parentheses; `set_destination` still accepts
a row of another kind as the person's own message; a kindless row with word fields passes
`WORDS_ROW` and is stored twice; `_block_key` accepts an unterminated quoted line; `_own_row`
also skips foreign-kind rows in the questions ledger on its write path; two `ConfigLines`
extend tests put the decoy before the real `until` and pass against `1c16629`; and a completed
Codex item's `turn_id` accepts an empty string.

## What Changes

- `record/config.py`: `_lines` strips `\n` then `\r` instead of dropping the last character.
- `record/paths.py`: a markdown link target runs to its matching `)` by counting parentheses.
- `record/destinations.py`: `set_destination` counts only rows whose kind is absent or `words`.
- `record/rows.py`: `WORDS_ROW` requires `kind` with the value `words`, as `READING_ROW` does.
- `record/record.py`: the foreign-kind skip applies only to the words kind (a field on
  `EntryKind`), so `store_questions` keeps stopping on a foreign-kind row.
- `install/hermes_hooks.py`: `_block_key` refuses an unterminated quoted line.
- `tests/test_eleventh_audit_record.py`: the two decoy lines move after the real `until` line.
- `extraction/extract_codex.py`: a completed item's `turn_id` must be a non-empty string.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

Source and tests under `src/symphron/{record,extraction,install}` and `tests/`, within each
file's 500-code-line limit.
