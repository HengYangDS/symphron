## Context

The review report is at `build/evidence/twelfth-audit-fixes/review.md`; each finding carries
its scenario and smallest fix.

## Goals / Non-Goals

**Goals:** fix every finding of the review; keep `mise run check` green.

**Non-Goals:** no other behavior change; the Codex and Hermes history sets stay in their place
for a later change.

## Decisions

- `install.apply` and `target_home` use the same `inspect` helpers as the check and the trust
  probe, so plan, apply, check and uninstall agree under `HERMES_HOME` and `CODEX_HOME`.
- The delivery spec is amended by a MODIFIED requirement delta in this change.
- `hermes_chats` checks every row's role, then counts only chat-related sessions.
- `read_seen` ignores a line whose mark is not a 64-character hex digest.

## Risks / Trade-offs

- A companion file truncated mid-line is ignored rather than failing the update.
