## Context

The eleventh audit reports are in `build/evidence/eleventh-audit/` (record-core.md,
record-view-items.md, cli-screen-reading-delivery.md, extraction.md, install.md); each finding
carries its scenario and smallest fix.

## Goals / Non-Goals

**Goals:** fix every reported finding, each with a test that fails before the fix; keep the full
suite and `mise run check` green.

**Non-Goals:** no new feature and no ledger or body format change.

## Decisions

- `config.py` splits TOML lines with a shared `_lines(text)` that splits only at `\n` and drops
  a trailing `\r`, so U+0085/U+2028/U+2029 stay inside strings and comments; `extend` splits
  keepends the same way so line indices stay aligned.
- `hermes_hooks._check_block` accepts only a block-mapping key line: refuse `{` or `[` as the
  first body character, require a quoted key to close before `:`, and require a plain key's
  colon to be followed by a space, a tab or the end of the line.
- `hermes_chats` catches `UnknownFormat` only around the two `_columns` calls, so a store
  without the criteria columns yields no chats, as the install spec's "without a store or its
  columns it says nothing of chats" states, while a later parse fault stays a chats fault; this
  supersedes the sixth-audit review fix that had `hermes_chats` raise on a missing column.
- The question log keeps stopping on a row of another kind as its spec requires; the words
  ledger skips such a row, so a stored non-words row under the same prefix no longer refuses a
  word as a rewrite.
- Rows of another kind in the words ledger are skipped like the readings and items ledgers do;
  the question log keeps stopping on a row of another kind as its spec requires, and a row
  without a kind stays a fault.

## Risks / Trade-offs

- A quoted `hooks:` key line with escaped quotes is refused unless its closing quote is
  followed by `:`; such a line is not one the editor writes.
- `view.py` is at its 500-line limit; the new prompt-path suffixes and block-start pattern
  replace existing lines.
