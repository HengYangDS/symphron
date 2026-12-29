## Why

`seventh-audit-fixes` made `items._item_rules` refuse any field label for which
`view.label_reads_back` is false. The host's two records hold hundreds of existing labels that
contain a colon (timestamps such as `G-1, NOTE 2026-11-26 12:55`), which the body grammar does not
read back as the same label. Loading those ledgers now raises `ItemFault`, so the projection
hook fails for every session the `ethos-product` and `supply-chain` records serve.

## What Changes

- `items._item_rules` refuses a field label or value containing a line-break character (which
  could forge body structure) and no longer refuses a label that does not read back through the
  body grammar. New labels written through `symphron item` are still refused by
  `item_write.validate`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Reading existing ledgers with colon-bearing labels is what the record already holds; the
spec's parse-back statement governs newly written items.

## Impact

`src/symphron/record/items.py` and `tests/test_seventh_audit_record.py`.
