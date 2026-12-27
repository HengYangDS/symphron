## Why

The destination mark is read by two functions with opposite policies: `mark()` treats a
malformed or unreadable mark as absent and overwrites it, while `_after()` raises
`DestinationFault` on the same file, so what happens depends on which call runs first.
`awaiting` compares the mark's raw count against the rows of the words ledger while `applied`
re-reads that ledger through `_own_words` inside its lock. `record/destinations.py` also owns
the agent-facing prompt section that delivery renders and the CLI parser and usage strings for
`symphron destination`, so it imports `symphron.screen` and formats text for another layer.

## What Changes

- `destinations.Mark` owns the mark file: `read()` returns the count or None when absent and
  raises `DestinationFault` on a mark that cannot be read; `write(count)` writes it once, whole.
  `mark` and `awaiting` both use it.
- `applied` takes the same `words` rows input as `awaiting`.
- The prompt-section renderer moves to `delivery/destination_section.py`; the command and its
  usage move to `record/destination_cli.py`, beside `entry_cli.py` and `item_cli.py`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Ownership moves; the accepted specification already describes the behaviour.

## Impact

`src/symphron/record/destinations.py`, new `record/destination_cli.py` and
`delivery/destination_section.py`, `delivery/context.py`, `record/__init__.py` and the
destination tests.
