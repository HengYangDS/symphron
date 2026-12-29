## Context

The seventh audit reports in `build/evidence/seventh-audit/` (extraction.md, record-core.md,
record-view-items.md, cli-screen-reading-delivery.md, install.md) list 36 findings against
cf1ac8f. Each finding carries its scenario and fix.

## Goals / Non-Goals

**Goals:** fix every reported finding, each with a test that fails before the fix; keep every
file under 500 effective code lines; keep the full suite and `mise run check` green.

**Non-Goals:** no new feature, no change to the ledger formats, and no redesign beyond the
finding's stated fix.

## Decisions

- Shared rules stay at their owner: destination writer validation reuses `validate.writer`;
  `hermes_chats` reuses extraction's session validation and message counting; the item
  label check reuses `label_reads_back`.
- Spec wording that contradicts accepted behavior is corrected in the spec, not the code,
  where tests already pin the behavior (install absent-agent reply form, Codex hook output).
- Dead code reported by the audit (unreachable registry check, unused `withdrawn`,
  unused `body_path` and `BodyFault` except) is removed rather than kept.

## Risks / Trade-offs

- Some findings change error text or validation strictness for malformed inputs; existing
  tests asserting the old strings are updated with them.
- The `extend` inline-TOML finding is fixed by refusing the inline layout at `records()`,
  the smaller change.
