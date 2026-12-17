# Design

## Context

`record/config.py` reads the TOML configuration, finds the `[[record]]` table `record extend`
rewrites, and parses `[judge]`. `record/registry.py` reports records and writes a new declaration.
`record/view.py` checks a record body's items against their Plans.

## Goals / Non-Goals

**Goals:**

- Every defect found in the 2026-12-17 review of these three modules is fixed at its root, with one
  regression test each.

**Non-Goals:**

- No change to the record format, the configuration schema, the command output shape or the
  specification.
- The `outside()` prompt that points at `install --check` belongs to another workstream and stays.

## Decisions

- **`_end_line` ends a table at any header.** The name of the record table decides the table only
  when the table ends. The current loop ends the table at a non-record header but discards the
  match it had found, so a record followed by `[judge]` or another table is never returned. Treat
  any line matching a table header as the end of the current table, and start a new record table
  only for `[[record]]`.
- **Only records in force conflict.** `records()` already checks, over the records in force, that no
  session or conversation id is served twice. The second loop, which made an expired record's ids
  conflict with a record in force on every read and so broke `record status` and the hooks for a
  valid configuration, is deleted. `record init` still refuses any session or conversation id it is
  given that a record in force lists under either `sessions` or `conversations`, as the
  specification's "A session another record serves" scenario requires; that check moves into
  `declare()`, where the ids being given live.
- **Today is a valid new end date.** `_serves()` and `records()` treat `until >= today` as in force,
  so `extend` refuses only a date before today. The error message asks for today or later.
- **Path expansion is a fault, not a crash.** `Path.expanduser()` raises `RuntimeError` for a
  `~user` that does not exist. Each place that expands a user path converts that `RuntimeError` to
  the fault its caller already handles: `ConfigFault` in `_absolute`, `JudgeFault` in `judge()`,
  `RecordFault` in `declare()` for the body and each scope root, and no folder for a payload working
  directory in `folder_of()`. `real()` is shared by all three, so `ValueError` and `RuntimeError`
  are handled at each call and reported by the caller's fault.
- **`record init` validates before it writes.** The declaration text is encoded before the ledgers
  folder is created, and a `UnicodeEncodeError` becomes `RecordFault`; reading the body catches
  `OSError` and reports the path. The body is read with `read_bytes()` only when it is a file, and a
  directory or missing path still stops as "cannot be read".
- **Identifier boundary.** The Plan check requires the identifier not to be preceded or followed by
  a letter, a digit, `_` or `-`, so `T-1A`, `T-1_old` and `X-T-1` no longer count as `T-1`. A
  space, `.`, `,`, `)` or end of line still ends the identifier.
- **One delivery-log read.** `_report` calls one reader that returns the last delivery time and size
  and the sorted carrier agents from a single pass over `deliveries.jsonl`, converting the last
  stamp to local time once. The error case stays: an unreadable or undecodable log reports no
  delivery and no carriers.

## Risks / Trade-offs

- Removing the expired-record conflict check accepts configurations that were refused before. That is
  the specified behaviour; a configuration with two records in force sharing an id is still refused.
- Allowing `until == today` extends a record that is in force today; the next day it expires again.
