## Context

The review report is at `build/evidence/close-eleventh-audit-review-followup/review.md`; each
finding carries its scenario and smallest fix.

## Goals / Non-Goals

**Goals:** fix all three Minor findings, with a test that fails before the fix for each change
of behavior; keep the full suite and `mise run check` green.

**Non-Goals:** no other change to the touched behavior.

## Decisions

- `_link_target` returns the text it walked so far, already unescaped, when no `)` closes the
  target; a `<...>` destination ends at the first `>` that is not escaped by a backslash.
- The words-kind rule lives once in `rows.is_words`, called by `_words_row` and the four
  filters.

## Risks / Trade-offs

- Escapes inside `<...>` stay literal; a prompted path holding a backslash escape inside
  angle brackets is not a realistic input.
