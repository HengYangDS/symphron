## Why

The projection sends every item in force on every prompt, within one character budget. A record
with a few hundred items is cut on nearly every delivery, so items that have nothing to do with the
directory a session works in or the paths a prompt names push out the ones that do. The approved
product design (§6.6) lets each item state where it applies, and makes each projection select the
items that apply to the session's directory or to a path named in the prompt.

## What Changes

- **Applicability on an item.** An item version may state `applies`, a list of path patterns
  (directories or files); an item without it applies everywhere, as every existing item does. A
  relative pattern resolves against the record's repository root; an absolute pattern stands as
  written. `item add` and `item change` take `--applies PATTERN` (repeatable) and `--everywhere`;
  the generated body shows the patterns as an `Applies to` field; `item split` children inherit
  the parent's applicability; `item list --record NAME` lists each item with where it applies.
- **Selection in the projection.** On each prompt the projection keeps the items that apply
  everywhere, the items whose pattern covers the session's current directory, and the items whose
  pattern meets a path named in the prompt text; the choice depends only on the item's
  applicability, the session's directory and the prompt text. Items not selected are left out and
  named by count in one header line with the `item list` command; the budget rules then apply to
  the selected items only. When neither a directory nor a prompt text is known, every item is
  selected, as before.
- **Hook inputs.** The Claude Code, Codex and Hermes hooks pass the session's directory and, on a
  prompt, the prompt text into the projection.
- **Documentation.** Both guides describe applicability, the new flags, `item list`, and the
  projection's selection.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: an item version may state where it applies; the item commands, the generated body and
  `item list` carry it; the projection selects items by applicability and names the count not
  selected.
- `delivery`: the Claude Code, Codex and Hermes hooks give the projection the session's directory
  and the prompt's text.

## Impact

Source: `record/items.py` (validation and rendering of `applies`), `record/item_commands.py`,
`record/item_fields.py`, `record/item_cli.py`, `record/view.py` (selection, header line, budget),
`delivery/hook.py` (inputs from the payload), `conventions.toml` (body label), `cli.py` (usage).
Tests: new projection-selection tests; item command, body, import and hook tests. Documentation:
the record section of both guides. Data: the items ledger keeps its format; an item entry without
`applies` applies everywhere, so existing records need no rewrite. Giving existing items their
applicability is a migration step run after this change lands, with the item commands; it is out
of scope here.
