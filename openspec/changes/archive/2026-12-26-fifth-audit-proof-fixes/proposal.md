## Why

The full proof of `fifth-audit-fixes` failed once at local midnight because the existing
`Stamps.test_one_stamp_form_is_shared` compared the UTC date of a stamp with its local date,
which is the next day east of UTC after midnight. The test was flaky by construction.

## What Changes

- The test compares the converted local time with the same instant converted in the test, not
  with the UTC date string.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The test now matches the accepted behaviour it was written for.

## Impact

`tests/test_cli_edges.py` only; no source module changes.
