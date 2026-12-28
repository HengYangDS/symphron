## Why

An independent review of `close-append-argument-checks` found that `aliases` is still
silently ignored for an `EntryKind` with `alias` true but no `prefix`: `append` accepts the
aliases, while `_Committed.settle` consults an alias only inside its `kind.prefix is not
None` branch, so a duplicate is stored. `_store` also forwards aliases whenever `kind.alias`
is true.

## What Changes

- `append` refuses `aliases` unless the kind both sets `alias` and has a `prefix`.
- `_store` passes aliases to `append` only for such a kind.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Only misused arguments are refused earlier.

## Impact

`src/symphron/record/record.py` and `tests/test_record_entry_identity.py`.
