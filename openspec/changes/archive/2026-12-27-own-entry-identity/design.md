## Context

`store_words` and `store_questions` each read the ledger, index the committed entries, decide
which incoming entries are already present through a local `present()` closure, scan the rest,
and call `append`, which reads the ledger again under the lock and decides the same question
with `key` and `same` (`record/record.py:232-346, 439-644`).

## Goals / Non-Goals

**Goals:** one description per ledger of what makes two entries the same; one settlement path
used before scanning and inside the lock; the existing refusal messages and results unchanged.

**Non-Goals:** no change to how entries are scanned, redacted or hashed; no change to other
ledgers' keys or to `append`'s raw mode.

## Decisions

- **EntryKind in record.py:** a frozen dataclass carrying `key`, `same`, `scan`, `rules`, and
  for words the `prefix` (agent, session, message_id, timestamp), `share_prefix` (a form answer
  shares its prefix with its siblings) and `alias` flag. `words_kind` uses a redaction-aware
  bidirectional same that ignores `index` when either side lacks it; `questions_kind` uses
  `_same_entry`.
- **One index and one settlement:** an internal index over the committed entries is built the
  way the kind says (by key, by prefix, and by record for aliases). `_settle` returns present or
  new, or raises `RewrittenWords` with the prefix identity (words) or the key identity. `_store`
  settles before scanning; `append` settles the scanned batch under the lock with the same
  function and the aliases carried alongside the batch.
- **append:** takes `kind` and optional aligned `aliases`; the old `key` keyword builds an
  `EntryKind` whose only equality is identity. `prepare`, `seen`, `with_entries` and
  `lock_held` are unchanged.

## Risks / Trade-offs

- Building the key index for words can now raise `LedgerFault` on a stored words entry whose key
  fields are missing, as `append` already did for other ledgers; row checks refuse such entries
  first when a store has entries.
