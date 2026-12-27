## Why

An independent review of `tighten-followup-review` found two remaining silent-ignore defects
in `append`: `aliases` passed with `key=` builds a kind whose `alias` is false, so the aliases
never affect settling and a duplicate is stored; `same=` passed without `key=` builds no kind
at all, so the comparison is ignored. The refusal test also placed the ledger in an existing
temporary directory, so it could not show that the pre-check avoids `mkdir`.

## What Changes

- `append` refuses `aliases` unless the kind in force has `alias` true, and refuses `same`
  without `key` or `kind`.
- The `BatchDuplicates` fixture puts `path` under a subdirectory and the refusal test asserts
  that the parent directory was never created.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Only misused arguments are refused earlier.

## Impact

`src/symphron/record/record.py` and `tests/test_record_entry_identity.py`.
