## Why

The independent review of `tenth-audit-fixes` (diff `719dbf3..834816f`, report at
`build/evidence/tenth-audit-fixes/review.md`) found no Critical or Important defect and three
Minor ones: `_excerpt` trims only one trailing bracket, so a cut on the `「` of a `」「`
separator leaves a dangling `」`; `entry_name.program` reads the `-S` operand as the program
when an `env` assignment word (`NAME=value`) precedes `-S`; and the new test classes in
`tests/test_ninth_audit_view.py` sit after the `__main__` guard, so running that file directly
skips them.

## What Changes

- `record/view.py`: strip trailing `「`/`」` in a loop when an excerpt is truncated, and cover
  the 55-character case in `ExcerptQuotes`.
- `install/entry_name.py`: skip an `env` assignment word before checking for `-S` or
  `--split-string`, and add `env FOO=1 -S hunter2` to `EntryProgram`.
- `tests/test_ninth_audit_view.py`: move the `__main__` guard to the end of the file.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

Source and tests under `src/symphron/{record,install}` and `tests/`, within each file's
500-code-line limit.
