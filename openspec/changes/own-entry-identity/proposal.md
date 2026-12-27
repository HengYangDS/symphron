## Why

The words and questions ledgers decide whether an incoming entry is already stored, new, or a
rewrite of a stored entry in two places: `store_words` and `store_questions` build their own
indexes and `present()` closures, then `append` rebuilds a key index and compares again with
`_same_entry`. The two paths match differently (one direction plus the alias and form-answer
rules against both directions), so a change to an identity field has to be made in lockstep.

## What Changes

- `record.py` declares an `EntryKind` per ledger: its key, how two entries are the same, the
  fields a store scans, its row rules, and — for words — the shared prefix, form-answer
  exception and completed-item alias.
- `store_words` and `store_questions` describe their ledger with `words_kind` and
  `questions_kind`; one index over the committed entries settles each incoming entry once into
  new, present or refused, and `append` uses the same settlement under the lock.
- The public `append(key=...)` shorthand stays, building an identical-entry kind.

## Non-Goals

No behaviour change for present, rewritten, alias or form-answer entries; no change to other
ledgers' keys.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Ownership moves; the accepted specification already describes the behaviour.

## Impact

`src/symphron/record/record.py` and its tests.
