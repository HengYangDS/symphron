## Context

The sixth audit reports in `build/evidence/next-audit/` (record-core.md, record-view-items.md,
cli-screen-reading-delivery.md, install.md, extraction.md) list 67 findings against 7b8470f;
the rebind commit a41142e changed no source. Each finding carries its scenario and fix.

## Goals / Non-Goals

**Goals:** fix every reported finding, each with a test that fails before the fix; keep every
file under 500 effective code lines; keep the full suite and `mise run check` green.

**Non-Goals:** no new feature, no change to the ledger formats, and no redesign beyond the
finding's stated fix.

## Decisions

- Cross-report duplicates are fixed once: the kindless reading predicate (`items.py`) and the
  fault catching in `registry.py`/`destination_cli.py`, and the Hermes rows/messages sum.
- Shared rules are defined once at their owner: line-break characters in `item_write.validate`,
  reading-row detection in one helper, label colon rules in `view.label_reads_back`.
- Test-only options and dead aliases are removed rather than kept.

## Risks / Trade-offs

- Some findings change user-visible warning text (Hermes behind counts, "questions" wording,
  `check` waiting); existing tests that assert the old strings are updated with them.
