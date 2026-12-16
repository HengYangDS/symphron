# Design

## Context

`audit-fixes` (archived 2026-12-16) made one prompt read the words ledger once and made a turn
end reuse the committed read `store_words` had already made. The turn end with a judge configured
still reads more: `store_words` reads `words.jsonl` once and `store_questions` reads
`questions.jsonl` twice (`entries(path)`, then `append`'s own `committed_entries(path)`), and after the
update `judge.propose` → `judge_message` → `_payload` → `judge.last_restated` reads
`questions.jsonl` and `words.jsonl` again.

Elsewhere: `extraction._criteria(name)` parses `criteria/<name>.toml` on every call;
`registry.declare` writes `declared.json` with `write_text` while the declaration above it
already goes through a scratch file and `os.replace`; `view.project`'s `size()` counts
`len(header(...)) + len(rules["precedence"]) + 23` while the four fixed lines it joins are
`header`, `precedence`, `## Basis` and `## To confirm` with three newlines between them (24);
`config._absolute` returns `real(value)`, and `os.path.realpath` raises `ValueError` on a path
holding a NUL byte; `config.folder_of` does the same for a payload's working directory, which
`hook.handle` catches only as `ConfigFault`; and `hook._claude_code_work` returns early for a
cursor whose offset equals the file size, without the last-line hash check
`extraction.read_claude_code` performs through `_still_there`.

## Goals / Non-Goals

**Goals:**

- A judged Claude Code turn end reads `words.jsonl` once and `questions.jsonl` once, including
  `store_questions`'s own append.
- The criteria files are parsed once per process.
- `declared.json` is replaced in one step, like the declaration and the session status.
- The budget estimate equals the rendered length of what it measures.
- No path string raises `ValueError` where a configuration fault or no directory is expected.
- A same-length rewrite of a Claude Code record's last line is read again from the start.

**Non-Goals:**

- Reading less than the ledgers' committed entries; a ledger is still verified on its one read.
- Caching ledger content or criteria per file time.
- Changing the half of the budget share, the wait for the lock, or any ledger, record or status
  format.

## Decisions

### 1. The judge's restatement lookup uses the update's own reads

`append(..., keep=...)` fills a caller's list with every entry the ledger holds after the call
(`[entry for _, entry in committed]` plus the new lines, under the lock, once the head is written).
`store_words` and `store_questions` take a keyword-only `keep` and pass it to `append`; when
`store_words` has no batch it fills `keep` from the committed entries it read. `store_questions`
now reads `committed_entries(path)` once and passes `seen=(committed, size)` to `append`, as
`store_words` already does; `keep` replaces the earlier list contents on every call.

`hook._claude_code_work(record, transcript, snapshots)` receives a dict and fills
`snapshots["questions"]` and `snapshots["words"]` through `setdefault` as its `one()` stores.
`handle` passes that dict to `propose(..., words=..., questions=...)`, which hands it to
`judge_message` → `_payload` → `last_restated(ledgers, session, message, *, words=None,
questions=None)`. Without a snapshot `last_restated` reads the ledger itself, so the review
path's `judge_message` callers are unchanged. An empty `questions` or `words` snapshot, which
a store that failed before `append` leaves behind, is read from the ledger like none.

Why not read the two ledgers once in `propose`: the store has already read them and appended under
the lock; a read there would be a second read of what the update just saw. Why not reuse only the
pre-append committed list: the restatement the agent just wrote and the words stored in the same
update are what the judge is asking about, so the snapshot must be the ledger after the append.

### 2. Criteria parsed once per process

`extraction._criteria` is decorated with `functools.cache`. The criteria are package data that
does not change while the process runs; callers only read the returned dict. `form_controls()` and
`conventions()` already cache their package data this way.

### 3. The adoption note is replaced in one step

`registry.declare` writes the JSON to `declared.json.<pid>.tmp` beside the note and calls
`os.replace`, removing the scratch on failure and raising the same `RecordFault` as before.
The scratch-and-replace is one helper, `record.config.replace_text`, exported from
`symphron.record` and also used for the declaration write, `config.extend`'s end date and the
hook's status JSON. `install.fileio.atomic_bytes` is not imported here: `symphron.install`
imports `symphron.record` (`install.check`), so the record package importing it would close a
package cycle.

### 4. The projection's fixed length is the frame it renders

`size()` measures `len("\n".join([header(len(kept), shortened, cut, False), rules["precedence"],
"## Basis", "## To confirm"]))`; `render()` joins those same four lines with the item lines in
between, and each item line's weight already carries its one newline. The literal `23` counted
`## Basis` and `## To confirm` (21) plus two of the three newlines between the four fixed
lines, one short of the 24 the frame takes.

The existing cut-order test in `tests/test_view_carry.py` chose a budget two characters below the
length it fits at, which the old estimate let pass with an over-budget result. Its budget is now
one character below that length, the exact fit after its one cut.

### 5. A NUL byte in a path is a fault, not a `ValueError`

`_absolute` catches `ValueError` from `real(value)` and raises `ConfigFault` naming the record and
the field. `folder_of` catches the same `ValueError` and returns `None`, as it already does for a
value that is not a non-empty string: a working directory the host cannot represent names no
directory, so no scope holds it and the hook serves no session by scope instead of raising out of
`handle`. Both were one kind of defect: a path the host rejects reached code that reads only
`ConfigFault` or `None`.

### 6. The end-of-file shortcut checks the last line

`extraction.incremental.still_there(path, cursor, size)` becomes the public name of the existing
private check (it already delegates to `extraction._still_there`), exported from
`symphron.extraction` and used by `read_claude_code` too. `hook._claude_code_work`'s `one()`
returns early only when `cursor.offset == size` and `still_there` holds. Otherwise it calls
`read_claude_code`, which sees the stale hash, starts from an empty cursor and reads the record
from its start; messages already stored are found under their keys and add nothing, and a message
whose text changed stops the store with `RewrittenWords`, which the update records as its fault.

## Risks / Trade-offs

- The snapshot is the ledger as the last store in this update left it. Another process appending
  to the same session's ledgers between that store and the judge call is not seen by this turn's
  restatement lookup; the next turn reads a fresh snapshot. Only entries of the same agent and
  session are looked at, and they share one record's ledgers.
- `functools.cache` returns the same dict to every caller for the process's life; a future caller
  that edits it would edit it for others.
- `still_there` opens the record and reads its last line (the cursor's `last_length` bytes) for
  each record whose offset equals its size, where the shortcut before read none; that is the cost
  of noticing a same-length rewrite.
- The exact frame may cut or shorten one item more than before in the one-character band the
  old estimate missed; the budget requirement asks for the cut.
- `folder_of` returning `None` for a NUL working directory leaves a session named only by a scope
  unserved with no line to the person; a payload that cannot name a directory is no different
  from one that names none in a record's scope check.

## Review Answers

The independent review of the whole change raised two should-fix points and four nice-to-have
points, answered here:

1. The projection notes said "three characters" where the old literal was one short; this design,
   `proposal.md` and `CHANGELOG.md` now say one character, and the literal 23 is explained above.
2. A `questions` snapshot left empty by a failed store is read from the ledger, as design §1 says.
   The `words` side is treated the same way.
3. `hook._claude_code_work`'s docstring says what `snapshots` receives, and `judge_message` and
   `propose` name their `words` and `questions` parameters.
4. `_committed` is public as `committed_entries` in `symphron.record`; `store_questions` imports
   it from the package surface.
5. The scratch-and-replace copies are one helper, `replace_text`, as design §3 says.
6. `tests/test_record.py` directly tests that `append(..., keep=...)` and `store_words` fill
   `keep` with the committed entries and replace earlier contents.

## Migration Plan

None: ledgers, records, status files and configuration are unchanged.
