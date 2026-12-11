## Why

`symphron install --check` prints a line for every declared record, and on a machine whose records
are healthy that line reads `record supply-chain: None`. The check's state carries a `fault` field
for every record, `None` when nothing is wrong, and the printer asks whether the field is present
rather than whether it holds a fault, so the healthy case prints the empty value and the item count,
the expiry and the body hash a person asked for are never shown.

## What Changes

- The check prints a record with no fault as its item count, whether it is in force or expired, and
  the body's current hash; a record with a fault still prints the fault.
- Nothing else changes: the check's state, the plan, the apply, the entries and the commands stay as
  they are.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `install`: the check's printed line for a record in force is stated, so that a healthy record's
  items, expiry and body hash are what a person reads.

## Impact

`src/symphron/cli.py` and `tests/test_install.py`. No configuration, entry, ledger or body changes;
a machine that already runs the check sees the corrected line on its next run.
