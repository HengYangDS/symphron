# Design

## Context

The proposal names three defects. Their instances, read at `4ca1437`:

- Replacing a file in one step is written three times. `install.fileio.atomic_bytes` writes a
  private scratch beside the target, flushes and syncs it, gives it the target's permission bits
  (0600 for a new file), replaces the file a symbolic link points to, and removes the scratch on
  any failure. `record.config.replace_text` writes a `<name>.<pid>.tmp` scratch without syncing it,
  creates files with the process's default mode, and replaces the link itself with a regular file.
  `record.record._write_head` syncs and creates 0600 files, but uses one fixed scratch name and
  leaves the scratch behind on a failure. `record` cannot import `install`'s copy: `install.check`
  imports `record`, so the reverse import would close a cycle.
- `audit-leftovers` threaded the update's ledger reads to the judge as `words=None, questions=None`
  through `hook.handle` → `judge.propose` → `judge_message` → `_payload` → `last_restated`, filled
  by a `keep` list parameter on `append`, `store_words` and `store_questions`. `None` means "read
  it"; after its review an empty list means "read it" too. The two cannot be told from "read, and
  it holds nothing".
- Six JSON reads call `json.loads` directly: `registry._declared`, the delivery-log and status
  reads in `registry` (three), `extraction.context`'s read of the session record from its end,
  and `judge`'s read of the sidecar's answer. A text nested deep enough raises `RecursionError`,
  which their `ValueError` handlers do not catch: `symphron record status` exits with a traceback
  on such a status file (reproduced 2026-12-17 on an invented home).
- `hook._note_proposal_failure` reads the session status after `_update` has written it, adds two
  keys and writes it back. `delivery/hook.py` measures 494 effective lines against the 500-line
  gate; `tests/test_hook.py` measures exactly 500.

## Goals / Non-Goals

**Goals:**

- One function in the product replaces a file in one step, and every whole-file write uses it.
- Every JSON text the product reads goes through `reading.loads`.
- The judge receives the ledgers as the update left them through a typed value with no sentinel.
- The session status is written once with the update's outcome and any proposal failure.
- `delivery/hook.py` holds the clients' entry points; the per-session state beside the ledgers has
  its own module.

**Non-Goals:**

- Changing any ledger, status, cursor, place or configuration format.
- Changing how ledger lines are appended; appends stay under `record.append`'s lock.
- The Codex and Hermes extraction paths, the criteria files and the guides: a separate read-only
  audit covers them, and its findings go to a later Change.

## Decisions

### 1. The one writer lives in `reading`

`reading` is the product's shared foundation: every other capability imports it and it imports
none of them. Its specification is one bounded read for every JSON text the product reads; the
one whole-file write is its counterpart, the rule for every file the product writes whole. The
function `reading.replace_file(path, data: bytes, mode: int | None = None)` is
`install.fileio.atomic_bytes` moved as it is: it follows a symbolic link to its target, keeps the
target's permission bits or uses 0600 for a new file, unless `mode` is given, writes a
`tempfile.mkstemp` scratch beside the target, flushes and syncs it, sets its mode, replaces the
target with `os.replace`, and removes the scratch on any exception. `os.replace` is atomic on POSIX
when both paths are on one file system, which a scratch beside the target guarantees.

Its callers: `install.fileio` keeps `atomic_text` and `sha256` and re-exports `atomic_bytes` as the
moved function, so `install`'s callers are unchanged; `record.config.replace_text` is removed and
`extend` and `registry.declare` call `reading.replace_file` with the UTF-8 bytes;
`record._write_head` calls it; the hook's state-file write calls it. Raising stays the caller's:
`OSError` from the writer is caught where each caller caught it before.

Alternatives considered: a new `fileio` capability package (a sixth package and a structure-spec
change for one function, rejected as an entity the need does not require); keeping it in
`install` and importing lazily from `record` (hides the cycle instead of removing it); keeping
`replace_text` and fixing it in place (leaves two writers, the defect this Change removes).
`tool-survey` (2026-12-17) found no installed library or tool for this; the standard library's
`tempfile` and `os.replace` are the parts it is built from.

Cost: one `fsync` per state-file write, about 0.4 ms each on this host, measured 2026-12-17 with
50 writes of a status-sized file.

### 1a. Every JSON read goes through `reading.loads`, and a test keeps it so

The six direct `json.loads` calls become `reading.loads`, whose refusal is a `ValueError`
(`NestedTooDeep`) the callers already catch. `tests/test_one_json_reader.py` parses every module
under `src/symphron` and fails on any `json.loads` or `json.load` call outside `reading`, naming
the file and line, so the rule is held by the suite and not by memory. `reading` itself is the one
place that calls the parser.

### 2. The update returns the ledgers it stored to; the judge reads the others once

`append`, `store_words` and `store_questions` lose `keep`. `append` returns the committed entries
after its write as a third value only to a caller that asks with `with_entries=True`; the two
stores pass it through as `(added, present, entries)` when asked the same way. Every other caller
keeps its two-value return.

`hook._claude_code_work` records, for each ledger a store succeeded on, the entries the store
returned, and returns them as `read`, a `judge.Ledgers` value (`words: tuple[dict, ...] | None`,
`questions: tuple[dict, ...] | None`), where `None` has exactly one meaning: this update did not
finish a store to that ledger. `_update` hands it with the stored messages to the judge step
(decision 3), which passes it to `judge.propose(..., read)`, and `_payload` calls
`last_restated(ledgers, session, message, read)`. `last_restated` reads a ledger from disk once
exactly when `read` holds `None` for it, and uses the tuple otherwise, empty or not. A store that
fails leaves `None`, so the judge reads that ledger itself; the empty-list fallback added by the
review of `audit-leftovers` goes.

Why keep a snapshot at all: one verified read of `words.jsonl` took 19 ms at 1,000 entries, 96 ms
at 5,000 and 376 ms at 20,000 (measured 2026-12-17 on a temporary ledger); this host's largest
words ledger is 4.4 MB, about 9,000 entries. The judge shares the update's time budget, so
re-reading what the update has just read is not free. The snapshot may miss an append another
process made after the store; the next turn's end reads afresh, and only the same session's
entries are looked at.

### 3. The proposal failure is part of the update's status

`hook._update` accepts an optional `after` callable, called with the stored messages and the
`Ledgers` once the work returns and before the status is written; what it returns is merged into
the status. `handle`'s `Stop` branch passes `after` that runs the judge on the person's messages
among them and returns `{"proposal_failed_at": now, "proposal_error": error}` on a failure, or
nothing. `_update` no longer returns the stored messages. The status is then
written twice per turn end, `running` at the start and the outcome at the end, and
`_note_proposal_failure` goes. The judge's time already comes from the update's deadline, so moving
it inside `_update` changes no time limit. A failure the judge raises outside its own handling is
caught in `handle`'s `after` and kept as the proposal's failure, so the update whose ledgers are
already stored stays `done`, as the accepted scenario "The sidecar cannot be run" requires.

### 4. The per-session state moves to `delivery/session_state.py`

The functions that name and read and write the files beside the ledgers, `_status_path`,
`_write_json`, `_cursor_path`, `_cursors`, `_place_path`, `_place`, `_reach` and `_status_line`,
move to `delivery/session_state.py` without changing what they do, named without the leading
underscore since the hook calls them across modules. `delivery/__init__.py` exports `Ledgers`
and `last_restated`, which the judge-read tests import through the package. `hook.py` keeps
`_update`, the three clients' work functions, `_context`, `_deliver`, `_served` and the three `handle` entries.
`tests/test_hook.py` is split the same way: the local-time tests (`LocalTime`) move to
`tests/test_hook_status.py`. Measured with ETHOS's own counter after the move: `hook.py` 407
effective lines (from 494), `session_state.py` 85, `tests/test_hook.py` 417 (from 500),
`tests/test_hook_status.py` 89.

## Risks / Trade-offs

- A state file written through the new writer is synced to disk on every write; at 0.4 ms each and
  a handful per turn end this is under the noise of a hook run.
- A configuration whose permission bits were 644 because `replace_text` created it keeps 644; only
  a file the product creates from now on is 0600. Tightening existing files is not this Change's
  to do.
- The judge's snapshot can miss an append made by another process after the store (unchanged from
  `audit-leftovers`).
- The status now reads `running` while the judge runs, up to its time limit, where before it read
  `done`. A hook the client kills during the judge leaves `running`, and the next projection says
  the update did not finish although its ledgers are stored; that projection only adds a caution
  and the next turn's end writes the status again. Writing `done` before the judge would cost a
  third write on every turn end with a proposal failure.
- `reading.loads` scans the whole text for brackets before parsing. A text with no more opening
  brackets than the limit skips the scan, so a large line of prose or tool output costs one count
  of each bracket character (about 20 ms for 10 MB) rather than a token scan (about 220 ms).
- The one-step writer's requirement sits in the `record` specification, where the symbolic-link
  report came from, while the code lives in `reading` and serves `install` and `delivery` too.
  The `reading` specification's Purpose names only the bounded read; moving the requirement is a
  wording change left for the next Change that touches `reading`.
- Moving functions between modules breaks any outside code that imported them by module path; they
  are all underscore names and none is in a package's `__all__`.

## Migration Plan

None: formats are unchanged, and a file the old writer left as a regular file in place of a link
stays as it is; the person restores the link once if they had one.
