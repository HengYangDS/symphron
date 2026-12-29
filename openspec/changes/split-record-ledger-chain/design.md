## Context

`record.py` measured 498 effective code lines. Its top half is the ledger file format: the
canonical JSON line, the head file, the chain check, and the advisory file lock; its bottom half
is how entries are identified and stored. The two halves are joined only by `append`, which
uses the file format to write and the entry kinds to decide what to write.

## Goals / Non-Goals

**Goals:** give the file format its own module so each file has one responsibility and
headroom; change no behavior.

**Non-Goals:** no change to the line format, the head file, the lock, or any public name.

## Decisions

- New module `src/symphron/record/chain.py` holds the file format and the lock; `record.py`
  imports its names (`GENESIS`, `LedgerFault`, `LedgerBusy`, `_line`, `_digest`, `_head_path`,
  `_read_head`, `_write_head`, `_checked`, `_committed`, `committed_entries`, `_pinned`,
  `verify`, `entries`, `_lock`, `ledger_lock`). Imports from `.record` and the package's
  `__all__` keep working because the names stay in `record.py`'s namespace.
- `chain.py` takes `conventions` from `..extraction` for the lock wait; `record.py` keeps its
  own import of `conventions` since callers take it from `.record`.
- Tests that call `_write_head`, `_line`, `GENESIS` or `_head_path` use `chain` directly.

## Risks / Trade-offs

- Tests patch `symphron.record.record.committed_entries` and `redact_texts`; `append` and
  `store_words` still look those names up in `record.py`'s namespace, so the patches hold.
