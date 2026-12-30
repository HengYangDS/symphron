## Context

Review of `close-field-label-review-notes` (`e330333..48264ca`) left two minor notes: a label
containing `*` passes the read-side check, and two doc wordings in the archived change.

## Goals / Non-Goals

**Goals:** refuse `*` in ledger field labels; correct the archived Impact list and design
wording.

**Non-Goals:** no other change to label handling; `adopt` and `parse_fields` already cannot
produce starred labels (`parse_body` raises or canonicalises).

## Decisions

- Refuse `"*" in k` beside the line-break and grammar-collision checks in `_item_rules`.

## Risks / Trade-offs

- None material; existing records have no `*` in labels.
