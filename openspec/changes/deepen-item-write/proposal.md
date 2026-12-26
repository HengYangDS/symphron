## Why

The rule that the items ledger, the generated body and the declared hash move together under
one lock is split across `item_commands.py`, `item_import.py` and `item_fields.py`, with
private imports both ways. The import path owns its own backup and rollback loop, and field and
reading validation is invisible from the commands that depend on it.

## What Changes

- One package `record/item_write/` holds the single public interface for every item write:
  add, change, read, set_state, withdraw, split, adopt, render_body, start, show_item,
  list_items and writer. Its internals are split by job: validate, transaction and commands.
- The transaction module owns the lock, body guard, staging, items and readings appends, body
  replacement, declared hash note, roll-forward and the adopt backup and rollback.
- `item_commands.py`, `item_import.py` and `item_fields.py` are removed; callers import the
  package. Observable behaviour, errors, exit codes, impact text and recovery paths do not
  change.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Ownership moves; the accepted specification already describes the behaviour.

## Impact

`src/symphron/record/item_write/`, `item_cli.py`, `registry.py`, `record/__init__.py`, and the
test imports and patch targets that named the removed modules.
