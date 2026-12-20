## Context

The items ledger is append-only JSON lines, one entry per version. `append` encodes every ledger
line with `sort_keys=True`, so a stored entry's `fields` object reads back with its labels sorted.
`render` draws the body from those entries; `_field_lines` puts `Words`, the reading, `Relations`
and `Applies to` first, then every other field in the order the dictionary holds it. A command
renders the body from the entries it holds in memory: the parsed body during `record import`, or
the loaded entry with a new field added during `item change`. Those dictionaries keep insertion
order, not label order.

Both real records (`supply-chain` and `ethos-product`) were imported with `record import` on
2026-12-20. Their bodies list the other fields in the original body's order (`Context`, `History`,
`Carrier`, `Plan`), while the ledger read back generates them in label order (`Carrier`,
`Context`, `History`, `Plan`). `symphron record status` reported the body changed outside the
product, and every item command would stop at the guard before appending.

## Goals / Non-Goals

**Goals**

- The text `render` generates depends only on each item's labels and values, never on the order
  a dictionary holds them in.
- The body written by `record import`, `record init` and the item commands equals the text
  generated from the ledger read back.

**Non-Goals**

- No change to the ledger line encoding, its key order or its hash chain.
- No change to what a field means or which fields an item carries.
- No backfill of the two imported records here; `symphron record render` rewrites them once the
  fix is installed.

## Decisions

### The render orders the remaining labels

`_field_lines` writes the other labels from `sorted(fields.items())`. Sorting in `checked()` instead
would make the in-memory entries match the stored ones, but `render` on a plain dictionary would
still depend on dictionary order and the order would still be decided by the ledger's serializer
rather than by the generator. Ordering the fields where the body is written makes the generator
answer for its own output.

### The ledger keeps its serialization

`append` still encodes lines with sorted keys; stored bytes and the hash chain are unchanged.
Sorting at render touches no stored format and no existing ledger.

### Review findings

Two findings came back from the independent review, both answered in code.

- `adopt` built the render map from the body's readings alone, while `latest_texts` also reads a
  pre-existing `readings.jsonl`, which `record init` accepts. An item whose reading was stored
  without a `Reading` line wrote a body that differed from the render. The map now starts from
  `latest_texts(ledgers)` and the body's readings override it; a test imports a body against a
  stored reading and checks the reading appears in the generated body.
- The `item change` round-trip shared one test with the adopt round-trip, so on the unfixed code
  the change step was never reached. It is now its own test, starting from an imported body in
  sync, and fails independently on the old `_field_lines`.

## Risks / Trade-offs

- A migrated body lists the fields other than `Words`, `Reading`, `Relations` and `Applies to`
  alphabetically instead of the original body's order. Only the order changes; `body.before-items.md`
  keeps the original bytes read-only until the migration is accepted.
- An item's fields are now compared and read as a mapping; nothing in the product relied on the
  stored order of the remaining labels.
