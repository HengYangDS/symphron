## Context

The ninth audit reports are in `build/evidence/ninth-audit/` (record-core.md,
record-view-items.md, cli-screen-reading-delivery.md, extraction.md, install.md); each finding
carries its scenario and smallest fix.

## Goals / Non-Goals

**Goals:** fix every reported finding and duplicated-rule note, each with a test that fails
before the fix; keep the full suite and `mise run check` green.

**Non-Goals:** no new feature, no change to the ledger formats, and no redesign beyond the
finding's stated fix.

## Decisions

- The changed mark compares links among items in force, not among the current directory's
  shown ids; `changes` renders with `beside` restricted to `record.ids`, and the session keeps
  held ids in force across directories, so a directory switch is not a change and a later
  change keeps its relation in the directory where it applies.
- `adopt` records the fsync before closing the backup file; uninstall records whether the path
  was a symlink at apply time and treats a later symlink as a mismatch.
- JSON serialization falls back to `ensure_ascii=True` only when the UTF-8 encoding fails.
- Hermes accepts block-list items at the event key's column (or four spaces) and refuses the
  other layouts as before.

## Risks / Trade-offs

- Error text and `left_out` reasons change in a few extraction paths; tests pinning the old
  labels are updated with the fix.
- The Hermes indentation acceptance widens what the editor accepts; mixed item indents remain
  refused.
