## Context

The tenth audit reports are in `build/evidence/tenth-audit/` (record-core.md,
record-view-items.md, cli-screen-reading-delivery.md, extraction.md, install.md); each finding
carries its scenario and smallest fix.

## Goals / Non-Goals

**Goals:** fix every reported finding, each with a test that fails before the fix; keep the full
suite and `mise run check` green.

**Non-Goals:** no new feature and no ledger or body format change.

## Decisions

- The config scanners track TOML multi-line basic and literal strings and bracket depth, so a
  table header or `until`/`name` line inside a string or nested array is not read as one.
- `install` records the resolved path (`"real"`) at apply; uninstall and rollback refuse when
  the path resolves elsewhere, and manifests from before the field keep the existing guards.
- A shown assistant record's `_judged` mark includes its shown text blocks while keeping call
  ids for control blocks, so changed text stops while a repeated call keeps its offer rules.
- A Codex completed item of a turn with a waiting message that it does not match is carried and
  checked at the end of the read, so a continued read advances past a valid split.
- Hermes clarify responses carry their response position in the event and in the group key.

## Risks / Trade-offs

- Resolved-path refusal reports `mismatch` for a path reached through a newly made parent link
  even when the bytes are right; the person can restore by hand.
- `view.py` is at its 500-line limit; added checks replace or compress existing lines.
