## Why

An independent review of `refuse-alias-without-prefix` found that `_store` now silently
drops a non-None `aliases` argument for a kind that does not use aliases: before that
change it forwarded the list to `append`, which refused it. No current caller reaches this
path, but a future caller would lose the aliases without an error.

## What Changes

- `_store` refuses a non-None `aliases` argument unless the kind sets `alias` and has a
  `prefix`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Only an internal misuse is refused earlier.

## Impact

`src/symphron/record/record.py` and `tests/test_record_entry_identity.py`.
