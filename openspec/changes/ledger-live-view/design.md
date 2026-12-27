## Context

Five readers filter rows against `ledgers.withdrawn()` themselves (`state.py:187`,
`view.py:238,459`, `destinations.py:87,293`), each reading `withdrawals.jsonl` again.
`withdraw_entry` calls `refused` before `append` and again inside `prepare`, where the held
ledger is read again instead of the committed withdrawals list.

## Goals / Non-Goals

**Goals:** one owner for "a withdrawn message is ignored"; one withdrawals read per Live; the
original ledger index kept for destinations; one duplicate check inside the lock.

**Non-Goals:** no change to withdrawal rows, to which ledgers can be withdrawn, or to reader
output.

## Decisions

- **Live:** `withdrawals.Live(ledgers)` caches the withdrawal set on first use and offers
  `rows(ledger, rows=None)` and `indexed(ledger, rows=None)` (original index, row) for the
  words and questions ledgers. `Ledgers.live()` builds one.
- **Readers:** `state.compute`, `view.verify_quotes`, `view.read_record` and
  `destinations._own_words` take an optional `live`; without one they make their own.
  `read_record` makes one Live and passes it to `agreement(words=..., live=...)` and
  `verify_quotes(..., live=...)`. `_own_words` uses `indexed` so a withdrawal before a message
  does not move its mark comparison. `set_destination` uses `live.rows("words")`.
- **withdraw_entry:** the held-message refusal is checked once before appending; the duplicate
  withdrawal is checked inside `prepare` against the committed entries passed to it.

## Risks / Trade-offs

- `Ledgers.withdrawn()` and the module `withdrawn()` stay exported for existing callers; only
  readers move to Live.
