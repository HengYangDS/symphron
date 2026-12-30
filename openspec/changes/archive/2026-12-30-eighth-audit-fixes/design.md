## Context

The eighth audit reports in `build/evidence/eighth-audit/` (record-core.md,
record-view-items.md, cli-screen-reading-delivery.md, extraction.md, install.md) list 26
findings against fa7ff5a. The shared finding on `record init` appears in two reports and is
one fix.

## Goals / Non-Goals

**Goals:** fix every reported finding, each with a test that fails before the fix; keep every
file under 500 effective code lines; keep the full suite and `mise run check` green.

**Non-Goals:** no new feature, no change to the ledger formats, and no redesign beyond the
finding's stated fix.

## Decisions

- Label reading: `parse_body` and `label_reads_back` share the plain reading, and a bold label
  must read back; `items._item_rules` keeps its grammar-collision and star checks for existing
  ledgers, which the read side still accepts.
- Redaction matching splits both sides on the mark pattern and matches token sequences so a
  wildcard on either side absorbs the next literal of the other.
- `record init` prepares the adoption (parse, `Applies to` patterns, item checks) before
  writing the declaration; `adopt` reuses that preparation under the lock.
- CLI broken-delivery finding: the test pins the empty exit-zero output while the spec says
  the hook names the failure on a prompt; the fix keeps the event names independent of the
  handlers so a prompt still names the failure, matching the spec.
- Screen sanitizing replaces every control character except newline and tab, plus lone
  surrogates, with U+FFFD before measuring and framing; existing pinned tests are updated to
  the displayed width.
- Pruning requires the folder to be a parent of the same item's file and the item's file to
  be under the install home.

## Risks / Trade-offs

- Error text and validation strictness change for malformed inputs; tests asserting the old
  strings are updated with the fix.
- Existing tests pin the control-character width and the empty broken-hook output; both are
  revised deliberately because the finding shows the old expectation contradicts the spec.
