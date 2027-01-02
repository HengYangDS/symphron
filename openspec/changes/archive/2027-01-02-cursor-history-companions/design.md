## Context

`twelfth-audit-fixes` moved Claude Code's `seen` marks into `<cursor>.seen`, an append-only
companion file the cursor only marks with `"seen": true`. Codex's `message_ids`, `item_ids` and
`triggers` and Hermes's `said` are still lists and maps inside the place JSON, rewritten whole on
every update.

## Goals / Non-Goals

**Goals:** the Codex and Hermes place JSON holds no history set; the companion file is append-only
and read incrementally; a place written by the previous version still reads and its sets are
carried over once.

**Non-Goals:** no change to what is extracted, to the place's other fields, or to Claude Code.

## Decisions

- The companion file is `<place>.history`, one JSON list of strings per line:
  `["message_ids", id]`, `["item_ids", id]`, `["triggers", turn, trigger]`, `["said", uid]`.
  A line that is not such a list is ignored, as a line cut mid-write.
- `read_codex` and `read_hermes` take `history_path`. When it is given, the place keeps
  `"history": true` and none of the moved keys, and `Read.history_added` carries the entries the
  caller appends after the words are stored. When it is absent, the read behaves as before.
- A place that still holds the moved keys seeds the sets and they are appended once, so an
  upgrade keeps the ids already returned.
- Hermes's rebuild of `said` from the store runs only when neither the companion file nor a
  legacy `said` exists.

## Risks / Trade-offs

- A companion line cut mid-write is ignored; the next read re-adds the entry it carried.
- Two companion files beside one place (`<place>.history`) never collide with another place.
