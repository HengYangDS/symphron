## Context

The review report is at `build/evidence/close-eleventh-followup-review/review.md`; each finding
carries its scenario and smallest fix.

## Goals / Non-Goals

**Goals:** fix both Minor findings; keep the full suite and `mise run check` green.

**Non-Goals:** no behavior change.

## Decisions

- `record.py` imports `is_words` from `.rows` and uses it in `word_key` and `_words_same`.
- The `_link_target` docstring matches `design.md`: the first `>` that is not escaped by a
  backslash.

## Risks / Trade-offs

- None: a refactor and a wording change only.
