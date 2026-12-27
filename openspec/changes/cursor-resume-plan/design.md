## Context

`Cursor` in `extraction/incremental.py` holds `offset`, `last_length`, `last_sha256`, `state`,
`stored`, `replay` and `progress`. `read_claude_code` normalizes them after checking
`still_there`, builds a main walker and a replay walker, feeds lines before the boundary to the
replay walker, and swaps at the boundary. `ClaudeCodeRecord.__init__` coerces the saved state
and holds `offered` as a 5-tuple accessed by index.

## Goals / Non-Goals

**Goals:** one place decides the resume plan; the read loop has one start and one optional
replay boundary; state-shape migration is named in the walker that owns the state; the open
offer has named fields.

**Non-Goals:** no change to the cursor JSON shape, to replay rules, to the records read, or to
the state `ClaudeCodeRecord.state()` writes.

## Decisions

- **Resume plan:** `Cursor.resume(path, size)` checks the cursor still matches the record and
  returns a frozen `Resume`: `begins` (the stored offset reported as where the read began),
  `start` (the byte to seek to), `boundary` (the byte up to which lines rebuild the walker, 0
  when none), `state` and `replay_state` (the walkers' starting states), `kept` (offset and last
  line saved while a rebuild is unfinished) and `stored` (the boundary to keep). Its
  `finished(position, last_line, state)` and `unfinished(position, state)` build the next
  cursor.
- **Walker state:** `ClaudeCodeRecord.from_state(result, log, state=None)` builds a walker from
  saved state; `ClaudeCodeRecord.kept_state(kept)` reads the state a cursor dict holds (None
  for the older split `words`/`questions` shape), and `has_marks(state)` tells whether it
  carries `seen` marks, so a state without them is rebuilt by replaying.
- **Offer:** `Offered` is a frozen value with `tool`, `question`, `labels`, `call` and
  `timestamp`; `Offered.from_value` and `value()` convert to and from the stored list, keeping
  the same JSON.

## Risks / Trade-offs

- A cursor dict whose `state` is not a mapping still fails; `kept_state` keeps the previous
  coercion and only names the rule.
