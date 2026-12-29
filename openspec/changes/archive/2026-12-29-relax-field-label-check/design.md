## Context

The seventh audit finding on `items.py:109` asked for two checks in `_item_rules`: line breaks in
values and `label_reads_back` on labels. The first prevents forged body structure; the second
conflicts with existing ledgers on the host, whose labels are timestamps with colons
(`G-1, NOTE 2026-11-26 12:55`) imported before the write-side check existed.

## Goals / Non-Goals

**Goals:** let existing ledgers load and project again; still refuse labels and values that
break the rendered body's line structure.

**Non-Goals:** no change to `parse_body`'s grammar or to write-side validation.

## Decisions

- Keep the `LINE_BREAKS` check for both labels and values in `_item_rules`; drop the
  `label_reads_back` call there. `item_write.validate._check_label` keeps refusing such labels
  for new writes.

## Risks / Trade-offs

- A hand-written ledger row may still carry a label the body grammar reads differently; that was
  already true for the host's existing records and does not affect `render` or the ledger view.
