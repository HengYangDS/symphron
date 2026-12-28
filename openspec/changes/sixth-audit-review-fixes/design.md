## Context

The independent review of `sixth-audit-fixes` (a41142e..fb55c11) reported 12 findings: 1 on the
record view/items slice, 4 on install, 2 on record core, 3 on cli/screen/reading/delivery and 2
on extraction. Each has a concrete failing scenario in the review.

## Goals / Non-Goals

**Goals:** fix every finding, each with a failing test; keep every file under 500 effective code
lines; keep the full suite and `mise run check` green.

**Non-Goals:** no new feature, no ledger format change, no redesign beyond each finding's fix.

## Decisions

- **Switch detection:** move `_asks_json` from `record/item_cli.py` to `screen/flags.py` as
  `asks_json`, exported by `screen`; every command that reads `--json` uses it. `destination_cli`
  computes it from argv like `item_cli`/`entry_cli` and loses its `as_json` parameter.
- **Hermes item column:** `_item_fields` derives the key column from the first content column
  after the dash, or from the first content line for an own-line dash; deeper lines continue.
- **Uninstall home:** `uninstall(home, state)` requires `target_home(file) == home`, and every
  `before` name must be a plain name resolving inside its run directory.
- **Refused skill:** `Run.forget(path)` drops the item and its backup and persists; the skill
  loop calls it when a write fails after `record`.
- **Destination mark:** `DestinationFault` takes an optional `impact`; `set_destination` wraps a
  failed `mark()` in a fault whose impact says the destination was recorded. The no-hardlink
  fallback uses `O_CREAT|O_EXCL` and writes the content, replacing an empty mark.
- **Logging:** restore `screen/logs.py`, its exports, the `cli.main` call and tests.
- **Shown ids:** `shown = sorted((set(shown) | named) & read.ids)`.
- **Reading mode:** restore the optional `mode` argument and `replace_file as atomic_bytes`.
- **Hermes chats:** catch `UnknownFormat` in `install/check.py`; decorate `hermes_chats` with
  `primitives.stops_on_an_unexpected_shape`.

## Risks / Trade-offs

- Restoring the logging subsystem reverts the sixth audit's "unused logging" deletion because
  the accepted screen spec and both guides still require it; removing the requirement would be
  a separate capability change.
- The no-hardlink mark fallback again has a create-empty-then-write window, which is safe now
  that `Mark.read` treats an empty mark as absent and `Mark.write` replaces it.
