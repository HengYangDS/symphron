## Why

The record's items live only in its Markdown body. An agent edits the body by hand, the product
reads it back on every projection, and nothing checks that an edit was complete or well formed
until the next read. A reading is stored as a version only as a side effect of projecting the body,
and a hand edit can change an item, its level or its state without leaving any record of who
changed it. The approved product design makes the ledger the record and the body its view
(design §6.2): every item change is an append-only ledger entry, the Markdown body is generated
from the ledger and written atomically, and a hand edit stops the next command instead of being
silently adopted.

## What Changes

- **Items ledger.** Each record keeps `items.jsonl` beside its other ledgers. Each entry is one
  version of one item: its id, version, level, state, every body field except `Reading`, the action
  that wrote it (`create`, `change`, `state`, `withdraw`, `split`), its UTC time and who wrote it.
  The latest version of an id is in force; earlier versions stay. Reading text stays in
  `readings.jsonl`, where the latest version for an item is its current reading.
- **Item commands.** `symphron item add|change|read|state|withdraw|split` validate the whole
  change before appending: the id, the level and state the conventions know, the fields, the
  required fields of the item's level, and the reading text. A refused command writes nothing.
  `item read` appends the next version of a reading to `readings.jsonl`.
- **Generated body.** After every write the body is regenerated from the ledger and the readings
  and written in one atomic step, in the same record format 4 syntax the parser reads: one item
  per id in creation order, with a header that says the file is generated and names the commands.
  A hand edit makes the body differ from what the ledger generates; the next item command stops,
  names the changed lines, writes no ledger entry and leaves the body alone.
- **Record creation and import.** `record init` over an existing body imports it once into
  `items.jsonl` version 1, keeps the original bytes in `body.before-items.md` beside the ledgers,
  and then writes the generated body; with `--new` and a path that does not exist it creates an
  empty ledger and an empty generated body. `record import --record NAME` does the same one-time
  import for a record declared before this change. After import the ledger is the only source;
  there is no other hand-written body path.
- **Projection and status read the ledger.** The projection builds its items from the items
  ledger and the readings ledger and no longer reads or writes the body. `record status` counts
  items and lists defects from the ledger and reports a missing ledger or a hand-edited body.
  `destination set` checks item ids against the ledger.
- **Breaking.** A record without an items ledger is reported as needing `record import`; the
  projection fails until it is imported. Tests and guides that edited the body as the way to
  change items change to the commands, and the guide's record section describes the ledger, the
  commands and the generated body.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: adds the items ledger, the item commands, the generated body, hand-edit detection,
  the one-time import path, and reads items for projection and status from the ledger.

## Impact

Source: new `src/symphron/record/items.py`; changes in `record/view.py`, `record/registry.py`,
`record/destinations.py`, `record/__init__.py`, `conventions.toml` and `cli.py`. Tests: new item
ledger, command, generated body and import tests; updates to the view, record init, status,
destination command and hook tests that changed the body to change items. Documentation: the
record section of both guides. Data: existing words, questions, readings and destinations ledgers
keep their format and history; each existing record is imported once by `record import`.
