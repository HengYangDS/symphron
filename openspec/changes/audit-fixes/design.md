## Context

Both findings come from the audit of `dev` at `fae699b` on 2026-12-25, each reproduced by running
the shipped code:

- `record/view.py` `_prompt_paths` resolves each token that holds `/` and no `://`. It strips
  punctuation from the token's ends only, so `src/app.py:42` stays one path and meets no pattern
  that names the file.
- `install/inspect.py` `states` and `install/hermes_hooks.py` `states` answer `present` as soon as
  one Symphron entry at the event matches the declaration. A second, older Symphron entry at the
  same event is not counted, so the plan says the event is done and the apply leaves both.

## Goals / Non-Goals

**Goals:** a prompt that names `file:line` selects the items that apply to `file`; an event that
holds a second Symphron entry is reported `stale` and an apply leaves exactly one.

**Non-Goals:** no change to commands, output text, file names or ledger formats; no change to how
other tools' entries are treated; no change to what an apply writes when it does write.

## Decisions

- **Drop the line and column number in `_prompt_paths`.** After the surrounding punctuation is
  dropped, a trailing `:<digits>` and a second `:<digits>` are removed before the token is
  resolved. The number is a position in the file, not part of the path.
- **Count Symphron's own entries at the event.** Both state readers count the entries whose
  command is Symphron's, across every matcher group (JSON) or every list item (YAML). `present`
  requires exactly one such entry and that it is the declared one; any other count is `stale`,
  none is `missing`. The writers already replace every Symphron entry at an event with one
  declared entry (`_without_entries` then `_with_entries`; the YAML editor's `own` spans), so no
  writer changes.
- **Survey.** No implementation file is created by this change, so the `tool-survey` gate for a
  new code file does not apply; the two edits are in existing modules.

## Risks / Trade-offs

- A file whose name really ends in `:<digits>` is read as the name without that suffix. Such a
  name is rare, and the alternative (asking the filesystem which spelling exists) would make
  selection depend on files outside the record.
- An event that holds a second Symphron entry is now rewritten by the next apply. That is the
  intended repair: the second entry runs the hook twice.

## Migration Plan

None. An apply on a machine with a duplicate Symphron entry removes the duplicates at the next
run, which the plan reports as `stale` first.
