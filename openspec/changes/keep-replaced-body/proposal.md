## Why

Since 0.7.0 the items ledger is the only source of a record and the body is generated from it. Agents
still edit the body by hand: the projection, which they read at every prompt, does not say how an item
is changed. Such an edit reaches neither the ledger nor the projection. `symphron record render`,
which every refusal names as the way out, then replaces the edited body without keeping it or saying
that anything was lost.

## What Changes

- The projection's header says that the body is generated and that items are changed only with
  `symphron item`.
- `symphron record render` keeps a body that differs from the ledger's text beside the ledgers before
  replacing it, and prints where.

Out of scope: importing a hand edit into the ledger. The kept file holds the text, and the item
commands write it.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: `record render` keeps what it replaces, and the projection says how items are changed.

## Impact

`src/symphron/record/item_commands.py`, `src/symphron/record/view.py`, `src/symphron/cli.py`, their
tests, the English and Chinese guides and cases, and `CHANGELOG.md`. `record render --json` gains the
key `kept`.
