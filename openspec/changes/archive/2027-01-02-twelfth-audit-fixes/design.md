## Context

The audit report was delivered in the conversation on 2027-01-02 (four read-only slices at
head 57d8719); each finding names file and line.

## Goals / Non-Goals

**Goals:** fix every finding of the audit report, with a test that fails before the fix for
each behavior change; keep `mise run check` green.

**Non-Goals:** no unrelated behavior change.

## Decisions

- `real()` reads paths with `O_NONBLOCK` so a FIFO never blocks the hook.
- `no_directory` stops forcing `scoped` and no longer discards absolute prompt paths.
- Claude Code's `seen` set and the other per-file history sets move out of the shared cursor
  JSON into a companion file per ledger, appended and read incrementally.
- Hermes reading position stores the `message_uid` of its last row; a mismatch resets it.
- One helper resolves `.hermes` and `.codex` from `HERMES_HOME` and `CODEX_HOME`.
- `install --check` text prints each record's scope and sessions; the guides already say so.

## Risks / Trade-offs

- Cursor file format changes; a cursor written by the previous version still reads because the
  new companion file starts empty and `seen` is used only to avoid re-reading a rewritten
  record.
- Drift uninstall restores from the recorded ending; a carrier without a recorded ending keeps
  today's one-newline behaviour.
