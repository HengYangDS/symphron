## Context

`destinations.command` builds the list of declared records, filters it by `--record`, checks
expiry and refusal text by hand; `registry.in_force` owns the same lookup for the other record
commands.

## Goals / Non-Goals

**Goals:** one record-lookup rule and one refusal for every command that names a record;
`destinations.command` keeps only parsing, dispatch and formatting.

**Non-Goals:** no change to `set_destination`, `listing`, `destinations.section` or the
`in_force(home, None)` refusal; no change to item, entry or record commands.

## Decisions

- **Two registry entries:** `in_force(home, name)` keeps its single-name behaviour; a new
  `in_force_records(home)` returns the records in force today for a listing that names none.
  `in_force` raises the unknown-name fault with the status fix and the expiry fault with the
  extend fix.
- **Refusal:** `destinations.command` wraps its lookup in `except ConfigFault` and calls
  `screen.refuse_fault(name, fault, "nothing changed", ...)`, the same path `item_cli` uses,
  so the `Problem` title and fix come from the fault.
- **Tests:** a named destination lookup and `item list` on the same unknown or expired record
  produce the same refusal; an unnamed `destination list` reads only records in force.

## Risks / Trade-offs

- The destination refusal text changes for unknown names and drops the `run ` prefix on
  expiry; tests that pinned the old text are found by running the suite.
- `records(home, today)` can still raise `ConfigFault` for a broken config; the same
  `except ConfigFault` around the lookup still refuses it with "nothing changed".
