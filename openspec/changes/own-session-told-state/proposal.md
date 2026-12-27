## Why

What a session was told of its record is written as a plain dict in `delivery/context.py` and
validated field by field in `delivery/session_state.py`. The `every_turn` rule that keeps only
the prompt for a client that does not keep a hook's text lives in `context.py` beside the
write, while the validation and the reader live in `session_state.py`, so the two can drift.

## What Changes

- `session_state.py` defines an immutable `Told` value holding `record`, `items`, `unread`,
  `waiting`, `shown` (optional) and `prompt` (optional); it serializes to and validates from
  the existing on-disk JSON keys, so stored held files need no migration.
- `session_state.held(..., every_turn=False)` returns `Told | None` and applies the
  `every_turn` rule itself (keeping only `prompt`); `session_state.hold(...)` takes `Told`.
  A file that cannot be read or does not hold the shape returns `None`, as before.
- `context_of` passes values through `Told`; `session_state.trouble` takes `Told` instead of a
  dict; `changes` and `destinations.section` keep their interfaces.
- Observable behaviour, error text and the file locations and keys do not change.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Ownership moves; the accepted specification already describes the behaviour.

## Impact

`src/symphron/delivery/session_state.py`, `src/symphron/delivery/context.py`, and the delivery
tests that read the held state.
