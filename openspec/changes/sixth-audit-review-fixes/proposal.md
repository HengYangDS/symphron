## Why

An independent review of `sixth-audit-fixes` found 12 real defects across its five slices:
a raw `--json` check in the CLI reports usage refusals as JSON when `--json` is a flag's value;
the Hermes YAML item reader assumes one indent column; `uninstall` infers the expected home from
the manifest itself and joins `before` paths unchecked; a refused skill write stays in the
manifest; drifted-block removal detects CRLF inside the block body; a failed `mark()` after a
successful destination append is reported as nothing recorded; the no-hardlink mark fallback can
overwrite another writer's complete mark; deleting the logging subsystem left the accepted screen
spec and guides requiring it; the `shown` set is never pruned; `replace_file` lost its `mode`
argument so install restores permissions after the replace; `hermes_chats` raises `UnknownFormat`
that `install --check` does not catch; and a store lacking a message column raises `IndexError`
instead of `UnknownFormat`.

## What Changes

- `screen.asks_json` is the one switch finder, used by `item`, `entry`, `destination`, `record`
  and `install`; `destination` no longer takes a caller-computed flag.
- `hermes_hooks._item_fields` takes its key column from the first content column of the item.
- `uninstall(home, state)` requires every target under the given home and validates backup names
  inside their run; a refused skill write is forgotten from the manifest.
- `_without_block` takes the newline from outside the markers.
- `set_destination` reports a failed mark write with the impact that the destination was recorded;
  the no-hardlink fallback creates the mark exclusively and writes it, replacing only an empty one.
- The logging subsystem (`screen/logs.py`, `configure_logging`, `logger`, the CLI call and its
  tests) is restored to match the accepted screen spec and the guides.
- `delivery/context.py` intersects `shown` with the record's current ids.
- `reading.stage_file`/`replace_file` take an optional `mode` again and `install/fileio.py` aliases
  `replace_file` as `atomic_bytes` again.
- `install/check.py` catches `UnknownFormat` from `hermes_chats`; `hermes_chats` is decorated with
  `stops_on_an_unexpected_shape` so a missing column is an `UnknownFormat`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Every change restores behavior the accepted specs already state.

## Impact

`src/symphron/{cli.py,screen/,reading/,delivery/,install/,extraction/,record/}` and their tests,
within each file's 500-code-line limit.
