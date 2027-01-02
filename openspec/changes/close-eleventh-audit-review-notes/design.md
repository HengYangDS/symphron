## Context

The review report is at `build/evidence/eleventh-audit-fixes/review.md`; each finding carries
its scenario and smallest fix.

## Goals / Non-Goals

**Goals:** fix all eight Minor findings, each with a test that fails before the fix; keep the
full suite and `mise run check` green.

**Non-Goals:** no other change to the touched behavior.

## Decisions

- `EntryKind` gains `beside: bool = False`, set on `words_kind`; `_store` skips rows of another
  kind only for a kind that keeps entries beside its own, so the question log's write path still
  stops on a foreign-kind row.
- `WORDS_ROW` declares `kind` as a required field and checks it is `words`, so a kindless row
  with word fields is a fault rather than a second copy.
- A markdown link target ends at the matching `)`, counting nested parentheses.

## Risks / Trade-offs

- A words row written by an older version without `kind` is now refused on read; every writer
  in the product already writes `kind = "words"`.
