## Context

The sixth-audit review restored `screen/logs.py` because the accepted screen specification and
both guides require structured diagnostics. No module calls `logger`; the module exists for its
tests alone. ETHOS's `structured-logging` paradigm gap is reported only when a module outside the
declared screen package writes standard error directly, so retiring the requirement leaves the
paradigm check passing.

## Goals / Non-Goals

**Goals:** retire a requirement nothing exercises; close the small residual notes of the sixth
audit and its review.

**Non-Goals:** no new feature and no change to the frame, the JSON document or the hook protocol.
`verify()` stays: the record specification's ledger-integrity requirement states verification, and
its tests exercise it.

## Decisions

- **Logging:** remove the requirement from `openspec/specs/screen/spec.md` through a `REMOVED
Requirements` delta, delete `screen/logs.py`, its exports, the `configure_logging` call in
  `cli.main`, its tests and the guide sentence in both languages.
- **`append`:** refuse `wait` with `lock_held` (the lock is already held); refuse an alias for an
  entry whose `kind.key(entry)` is `None` (an alias names a stored entry's completed item and
  such an entry has no identity to settle against).
- **Small notes:** `split` distinguishes a repeated new identifier from one already in the
  ledger; `--limit` must be a positive number; list and show faults carry their own impact.

## Risks / Trade-offs

- A future need for diagnostics would re-add the logger and its requirement in its own change.
- Refusing `wait` with `lock_held` is stricter than before; no caller passes both.
