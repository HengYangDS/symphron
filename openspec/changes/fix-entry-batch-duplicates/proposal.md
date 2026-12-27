## Why

After `append` accepts a new entry into a batch it no longer records that entry in the index
`_Committed` uses, so a later entry of the same batch with the same identity is settled against
the committed ledger alone. The old `append` wrote each accepted entry into its identity map,
which made an equal repeat in one batch present and a differing repeat stop the batch with
`RewrittenWords`; both behaviours are now lost for `append`, `store_words` and `store_questions`.

## What Changes

- `_Committed.add(entry)` indexes an entry accepted into the batch, and `append` calls it for
  every new entry, so repeats within one batch are settled as committed entries are.
- `append` refuses `kind` together with `key` or `same`, and `aliases` whose length does not
  match the entries, instead of ignoring or misaligning them.
- `_words_same` compares a stored non-`words` row as different; the unused `word_matches`
  helper and its export are removed.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The accepted specification already says a message is stored once and never rewritten.

## Impact

`src/symphron/record/record.py` and `tests/test_record_entry_identity.py`.
