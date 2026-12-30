## Context

The independent review of `eighth-audit-fixes` is in the conversation; its findings are
summarized in the proposal.

## Goals / Non-Goals

**Goals:** fix every review finding and note, each with a failing test where behavior changes;
keep the full suite and `mise run check` green.

**Non-Goals:** no new feature and no change to the ledger formats.

## Decisions

- The redaction matcher keeps the same semantics (a mark on either side stands for any text),
  proven against brute force, but jumps over occurrences of the next literal with `str.find`
  and memoizes the visited states, so long runs stay fast.
- The label rule stays as implemented: `parse_body` and `label_reads_back` share the plain
  reading, a bold label must read back, and `items._item_rules` keeps its grammar-collision and
  star checks for existing ledgers; the archived design says exactly that.
- `user_unshown_flags` joins the other Claude Code criteria data rather than a literal in code.

## Risks / Trade-offs

- Existing ledgers with hand-edited labels are not given a new refusal; only the design text is
  corrected.
