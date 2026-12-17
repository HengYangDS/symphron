## Why

The deep review of 2026-12-17 found defects in how `symphron record` reads its configuration and
reports a record. `record extend` cannot find a record followed by another table; an expired record
still blocks a session id from a record in force; extending a record to today is refused although
the record is in force that day; an unexpandable `~user` path or an unreadable body escapes as a
traceback; a Plan that states `T-1A` counts as naming `T-1`; and `record status` reads each record's
delivery log twice.

## What Changes

- `record extend` locates the named record's `until` line in a record table that ends at any table
  header, and accepts today's date as the new end date.
- An expired record no longer reserves its session or conversation ids; only records in force
  conflict, as the specification already states.
- Every path the record commands accept is expanded under the command's own fault, and `record init`
  reports an unreadable or unencodable body before creating anything.
- A Plan's item identifier must end at a token boundary: `T-1A` and `T-1_old` do not name `T-1`.
- `record status` reads a record's delivery log once to report its last delivery and its carriers.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Each fix makes the code match the behaviour `openspec/specs/record/spec.md` already states.

## Impact

- `src/symphron/record/config.py`, `src/symphron/record/registry.py` and `src/symphron/record/view.py`,
  with tests in `tests/`. No specification, package metadata or other command changes.
