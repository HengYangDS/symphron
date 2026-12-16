## Why

`audit-leftovers` (archived 2026-12-16) closed the audit's six items, but its own review and the
retrospective of 2026-12-17 found three defects behind them that each have more than one instance.
The product replaces a file in one step in three different ways, and the one the record package
uses turns a configuration kept as a symbolic link into a regular file: with `config.toml` linked
to a file elsewhere, `symphron record init` leaves the linked file unchanged and writes a copy in
its place. The judge's ledger snapshot is threaded through five functions with `None` and an
empty list as sentinels, so a caller cannot say "I read it and it is empty". And the session's
status is read, changed and written back a second time to record a failed proposal, so a
concurrent update can drop that note. The same pattern holds for reading: six JSON reads bypass
the one bounded reader the reading specification requires for every JSON text, and `symphron
record status` stops with a traceback on a status file nested too deep.

## What Changes

- One writer replaces a file in one step for the whole product: it writes beside the file,
  flushes to disk, keeps the file's permission bits (new files are private to their owner), and
  replaces the file a symbolic link points to rather than the link. `record init`, `record
  extend`, the hook's state files and the ledger heads use it; the installer's own copy goes.
- The judge reads `words.jsonl` and `questions.jsonl` as the update left them through one
  explicit snapshot the update returns, with no sentinel values; a ledger the update did not
  store to is read once by the judge.
- A failed proposal is written into the session's status by the same write that records the
  update's outcome, not by a second read and write of the status.
- Every JSON text the product reads goes through the one bounded reader, including the adoption
  note, the delivery log, the status files `record status` reads, the session record read for a
  message's context, and the judge sidecar's answer; a test refuses any other JSON parse in the
  source.
- The per-session state the hook keeps beside the ledgers (status, cursors, places) moves out of
  `delivery/hook.py` into its own module, so the hook entry module holds the three clients' entry
  points only.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: a record's declaration keeps a symbolic link and the file's permission bits when it
  is written, and a new configuration file is private to its owner.
- `delivery`: a proposal that cannot be stored is recorded by the update's own status write.
- `reading`: the status, adoption note, delivery log and judge answer are among the bounded
  reads, and `record status` reports a record whose status is nested too deep.

## Impact

- Code: `src/symphron/reading/__init__.py` (the one writer), `src/symphron/install/fileio.py`
  (re-exports it, so `install.py` and `install_run.py` are unchanged),
  `src/symphron/extraction/context.py`, `src/symphron/record/config.py`, `registry.py`, `record.py`,
  `src/symphron/extraction/questions.py`, `src/symphron/delivery/hook.py`, a new
  `src/symphron/delivery/session_state.py`, `judge.py`, `delivery/__init__.py`.
- Tests: new `tests/test_atomic_write.py`, `tests/test_record_config_link.py`,
  `tests/test_one_json_reader.py`, `tests/test_hook_status.py` (split from `tests/test_hook.py`);
  changes to `tests/test_judge_reads.py`, `tests/test_judge_proposal_errors.py`,
  `tests/test_record.py`.
- No ledger, record, status or configuration format changes. Out of scope: the Codex and Hermes
  paths, the criteria files and the guides, which a separate read-only audit covers.
