## Why

The independent review of `relax-field-label-check` confirmed the change and left three
low-risk notes: `record import` (`transaction.adopt`) still refuses colon-bearing labels, so a
fresh import of the host's old body fails; the read-side relaxation has no comment saying why;
and a ledger label that the body grammar would read as a grammar field (such as `Reading: x`)
is accepted on read and renders ambiguously.

## What Changes

- `transaction.adopt` no longer calls `label_reads_back`; its rows go through the same
  `checked` rules as every other item entry.
- `items._item_rules` refuses a label the plain body grammar would read as a grammar field
  (`Words`, `Reading`, `Relations`) when it differs from that label, and says in one line why
  read-side no longer checks `label_reads_back`.
- Tests cover importing a body with a colon label and refusing a grammar-colliding label on
  read.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

`src/symphron/record/items.py`, `src/symphron/record/item_write/transaction.py`,
`tests/test_seventh_audit_record.py` and `tests/test_item_safety.py`.
