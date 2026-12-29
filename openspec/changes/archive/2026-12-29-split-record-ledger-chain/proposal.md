## Why

`src/symphron/record/record.py` is at 498 of the 500 effective-code-line limit after the sixth
audit and its review; the next small change to it would trip the pre-commit gate. It holds two
responsibilities: the ledger file format (line encoding, the head file, the hash chain and its
checks, and the write lock) and entry identity and storing (`EntryKind`, `_Committed`, `append`,
`_store`, `store_words`, `store_questions`).

## What Changes

- Move the ledger file format and lock into a new module `src/symphron/record/chain.py`:
  `GENESIS`, `LedgerFault`, `LedgerBusy`, `_line`, `_digest`, `_head_path`, `_read_head`,
  `_write_head`, `_checked`, `_committed`, `committed_entries`, `_pinned`, `verify`, `entries`,
  `_lock`, `ledger_lock`.
- `record.py` imports these names from `.chain`, so every existing importer and the package
  exports stay unchanged; behavior is identical.
- The tests that reach the file-format helpers import `chain` instead of `record`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. No behavior changes.

## Impact

`src/symphron/record/chain.py` (new), `src/symphron/record/record.py`, `tests/test_record.py`.
