## Why

`render` writes an item's fields in the order the entry's `fields` dictionary holds them, and the
items ledger stores each line with sorted keys (`append` serializes every ledger with
`sort_keys=True`). A dictionary that went through the ledger therefore comes back in label order,
while the dictionary a writer held when it rendered still had its own order. The two orders differ
whenever an item's fields are not already in label order: the real records imported with
`record import` hold such items, and `item add` or `item change` creates one whenever a new label
sorts before an existing label. The body written by the command then differs from the text
generated from the ledger that was just written, so `record status` reports the body changed
outside the product and the next item command stops at the guard, although nobody edited anything.

## What Changes

- The generated body writes an item's fields in one fixed order that does not depend on the
  dictionary's order: `Words`, `Reading`, `Relations`, `Applies to`, then the other labels in
  label order.
- After a write the body equals the text generated from the ledger read back, and the next item
  command proceeds.
- The ledger's line format and its key order stay as they are.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: the generated body is a function of the fields and their values, not of the order
  they are held in, so the body a command writes and the text a later read generates agree.

## Impact

`src/symphron/record/items.py` and the tests that render and import bodies. The two records
imported before this fix are made to agree by `symphron record render`, a migration step outside
this change.
