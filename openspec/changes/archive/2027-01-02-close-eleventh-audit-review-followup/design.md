## Context

The review report is at `build/evidence/close-eleventh-audit-review-notes/review.md`; each
finding carries its scenario and smallest fix.

## Goals / Non-Goals

**Goals:** fix all three Minor findings, each with a test that fails before the fix; keep the
full suite and `mise run check` green.

**Non-Goals:** no other change to the touched behavior.

## Decisions

- A words row is one whose `kind` is `words`; a row of another kind or without one is not the
  person's own words in the state computation, quote verification, own-word listing and
  destination setting. The write path keeps refusing to store beside a kindless row holding
  word fields.
- A markdown link destination in `<...>` is the text inside the brackets; otherwise the target
  runs to its matching `)`, with an escaped `(` or `)` literal and unescaped in the result.

## Risks / Trade-offs

- A words row written by an older version without `kind` is now skipped on read instead of
  refused during computation; every writer in the product already writes `kind = "words"`.
