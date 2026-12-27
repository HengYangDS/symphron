## Why

`destination set` and `destination list` look a record up with their own `records` call,
their own name filter, their own expiry check and their own refusal text, beside
`registry.in_force` which the `item`, `entry` and `record import` commands already use. The
two paths have drifted: the unknown-name fix differs and the expiry fix keeps a `run ` prefix
on one side only.

## What Changes

- `registry.in_force` gives the unknown-name refusal its fix (`run `symphron record status` to
see the declared records`); the expiry refusal keeps its existing message and fix.
- `registry` adds `in_force_records(home)`, every record in force today, for a lookup by no
  name; `in_force(home, None)` keeps its refusal.
- `destinations.command` resolves a named record with `in_force(home, record_name)` and the
  unnamed listing with `in_force_records(home)`, refusing faults with `screen.refuse_fault`;
  its own `records` call, name filter, expiry check and `Problem` blocks are removed.
- Observable behaviour other than the unified refusal text does not change; `set_destination`,
  `listing` and the result formatting stay as they are.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Ownership moves; the accepted specification already describes the behaviour.

## Impact

`src/symphron/record/registry.py`, `src/symphron/record/destinations.py`, and the destination
command tests.
