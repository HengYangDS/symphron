# Design

## Context

The audit report of 2026-12-17 names its must-fix defects at `25faecb`. The code, read in the
lane:

- `record.config.records` compares a name with `==` and keys `ledgers_of` by
  `os.path.realpath`, which keeps the typed letter case; `record.registry.declare` compares the
  chosen name with `==`; `real()` resolves links but not case. On a disk that ignores case, two
  records `NOTES` and `notes` are accepted, both map to `records/NOTES`, and their readings
  alternate between two bodies. A scope typed as `~/projects` for `~/Projects` is stored as typed
  and `covers` never matches the directory the hook reports.
- `delivery.hook.handle` filters the update's `fresh` messages by session and passes them to
  `judge.propose`, which takes the last group's last message. A message stored by another
  session's turn end is not in the later session's `fresh`, so no Stop judges it.
  `judge._answer_from` does `kind not in _KINDS`, which raises `TypeError` on a list or object.
  `hook.judge` now catches any exception from `propose` (committed in `cb045e9`), so the update
  stays done, but the answer is recorded as a proposal error instead of an abstention entry.
- `extraction.context._previous` matches only a `user` record whose `uuid` is the message id; a
  message sent while the agent worked is stored from an `attachment` record, so it is never
  found. The loop has no deadline check.
- `extraction.extract.ClaudeCodeWords` stores `str(answer)` for every form answer whose
  `str(answer).strip()` is non-empty, so `null` becomes `"None"` and a list becomes its Python
  representation, as the person's words.
- `install.install_run.Run.rollback` removes `self.root` before it checks `errors`; a restore
  that fails loses the only backup of the files it could not restore.
- `install.entry_name.program` falls back to `tokens[0]` when no token names a program, and
  splits on whitespace; `GH_TOKEN=ghp_… $(cat ~/x)` is named by the token, and a quoted path
  with spaces is named by its first word.

## Goals / Non-Goals

**Goals:**

- Close the seven must-fix defects above at their owners, with a failing test each that proves
  the defect on the current code.

**Non-Goals:**

- The codex/hermes question log and the should-fix findings of the audit; they are separate
  work.
- Changing any ledger format or the redaction rules of `secret-exits-stalls`.

## Decisions

- **Case folding at the comparison, not at the name.** `records` compares names with
  `casefold()` and keys `ledgers_of` by `real(record["ledgers"]).casefold()`, so a default
  ledgers path reached through a symbolic link resolves to the same directory as an explicit
  path to the link target; `declare` compares with `casefold()`. The declared spelling stays as
  written. A disk that treats two spellings as one place is the hazard; comparing the strings
  the same way is the smallest owner that catches both the name and the ledgers folder.
- **Name lookups stay exact.** `record extend`, `_end_line` and `proposals --record` match the
  declared spelling. Names are unique under case folding, so another spelling names no record
  and the command says so; writing the declared spelling is the one way to address it, and a
  mistyped case never reaches a record by accident.
- **On-disk spelling in `real()`.** On macOS `fcntl.F_GETPATH` on an open descriptor returns the
  path as the disk spells it. `real()` uses it when the path exists and the call succeeds, and
  falls back to `os.path.realpath` otherwise (a path that does not exist yet, or a host without
  `F_GETPATH`). Scopes, bodies and ledgers paths all pass through `real()`, so one change fixes
  every declaration-time comparison.
- **The judge picks from the words ledger.** `judge.propose` no longer takes the update's
  messages: it takes the session's last entry in `words.jsonl` whose source is `own` or
  `control`, builds the `Message` with `message_from_word`, and returns before running the
  sidecar when `proposals.jsonl` already has a `proposal` entry for that (agent, session,
  message_id, time, question). It reads the entries the update stored when it has them, and the
  ledger file otherwise. This subsumes the secret-exits-stalls lookup of the stored entry, since
  the ledger entry is the stored, redacted text. The cost is one read of `proposals.jsonl` (and
  of `words.jsonl` when the update stored nothing) on each turn end. That latest entry is never
  skipped: when it lacks a field the judge needs, `propose` raises naming the missing fields and
  the hook stores the failure as the update's `proposal_error`, rather than judging an older
  message in its place.
- **Context matches the id alone and obeys the deadline.** `_previous` accepts a `deadline`
  (`time.monotonic()` value) and returns `None` once it has passed; before the first block it
  returns at once. The message is found by `uuid` whatever the record's `type`.
- **Unknown kind is an abstention.** `_answer_from` checks `isinstance(kind, str)` before the
  membership test. The hook's catch stays as the last resort for any other defect.
- **Form answers must be strings and stay as typed.** Every value of `toolUseResult.answers`
  must be a `str`; any other raises `UnknownFormat` naming the record. An answer that is only
  whitespace is left out, and any other answer is stored with its own spacing, as before: the
  answer is the person's text, and a session read by an older version with the spacing kept
  would otherwise fail as rewritten words on its next read.
- **Rollback keeps its backup until restore succeeds.** `rmtree` runs only when `errors` is
  empty. A failed restore leaves the run directory and its `before-*` files for a later manual or
  retried restore, and the fault names the paths that could not be restored.
- **A hook entry is named without a value.** `program` tokenizes with `shlex.split`. When a
  token names a program it returns that program's last path segment; the printed name never
  contains the remainder of a token. When no token names a program, or the line cannot be
  tokenized at all, it returns the variable name before `=` of the line's first word when that
  word sets one and the name is an identifier, else the fixed text `a command`; on a quoting
  error no other word is read as a program, since it may belong to a quoted value.

## Review

The independent review of the change found six points, all answered in code or here:

1. The default ledgers path did not pass through `real()`, so a symlinked `records/<name>`
   shared with another record's declared ledgers was accepted. Fixed: `ledgers_of` keys by
   `real(record["ledgers"])`, with a test.
2. On a quoting error `program` scanned the raw split words and could print a word inside a
   quoted value. Fixed: on that error only the first word's variable name is read, with tests.
3. The delivery spec delta stated the redaction wording of `secret-exits-stalls`, which this
   branch did not carry yet. Fixed on rebase: the delta is written against the landed spec and
   keeps that change's redaction requirement and scenarios together with this one's.
4. Form answers were stripped, beyond the defect. Fixed: text is kept as typed; only blank
   answers are left out.
5. The judge skipped a malformed latest ledger entry and judged an older message. Fixed: it
   raises naming the missing fields; the hook records the failure on the update.
6. Record-name lookups in `extend`, `_end_line` and `proposals --record` match the declared
   spelling. Kept: the declared spelling is the record's one name (see Decisions); a lookup in
   another case fails with a message naming the record, and no data is touched.

## Risks / Trade-offs

- `F_GETPATH` is macOS-only; on other hosts `real()` behaves as before, and a case-insensitive
  disk elsewhere is not corrected. The tests that need a case-insensitive disk skip on a
  case-sensitive one.
- Reading the judge's pick from the ledger means a Stop with no new lines still reads
  `words.jsonl` (about 0.28 s at 9,000 entries, per the audit). Turn ends are the only caller and
  the judge call itself is bounded by the same deadline.
- A word ledger entry that lacks a judge field blocks judging until it is repaired: the update
  records the failure instead of proposing for an older message. The ledger is written only by
  `store_words`, so this can come only from an outside edit or a damaged file.
- A proposal entry that exists under the same key keeps the message out of the judge even when
  its answer was an abstention; `symphron review` handles rejudging, as before.
