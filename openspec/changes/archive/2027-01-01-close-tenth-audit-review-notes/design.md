## Context

The review report is at `build/evidence/tenth-audit-fixes/review.md`; each finding carries its
scenario and smallest fix.

## Goals / Non-Goals

**Goals:** fix all three Minor findings, each with a test that fails before the fix; keep the
full suite and `mise run check` green.

**Non-Goals:** no other change to excerpt, entry-name or test behavior.

## Decisions

- The excerpt trim runs in a loop while the truncated text ends with `「` or `」`, so a cut
  between two quotes drops both halves of the separator.
- For `env`, an assignment word is skipped before the option loop tests for `-S` and
  `--split-string`.

## Risks / Trade-offs

- None known; each change is a narrow guard or test-order fix.
