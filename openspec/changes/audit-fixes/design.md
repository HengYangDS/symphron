## Context

The audit measured the hot paths on this host with synthetic ledgers (python3.14; 1,000, 5,000
and 12,000 words entries): one verified pass of `entries(words.jsonl)` took 11.9 / 63.7 /
147.0 ms; one prompt projection (`project`) took 35.3 / 170.7 / 414.2 ms; one turn end
(`store_words`) took 77.4 / 158.7 / 331.1 ms. `reading.loads` was 10 to 29 times slower than
`json.loads` on one line.

The prompt path reads the words ledger three times: `hook._context` calls `project`, which
calls `verify_quotes` (one `entries(words_path)` pass) and then `compute` (a second pass); after
it, `review.accepted_waiting` reaches `accepted_cards` and `words_by_identity` (a third pass).
The turn end reads it twice: `store_words` reads `entries(path)` to classify messages, then
`append` re-reads and re-verifies the ledger in `_committed` under the lock. `judge.propose`
ends with `except Exception: pass`, so a proposal that cannot be appended is lost without a
trace and the session status already says `done`. `cli._proposals` rebuilds the words identity
key that `review.words_by_identity` already defines. `adapters/codex` and
`.agents/plugins/marketplace.json` are local-checkout leftovers named as stale in the archived
`share-guide` design: `deliver.py` logs the event name to the old `enabled.json` path and never
projects the record; the Codex delivery path is `symphron hook codex`, written into
`~/.codex/hooks.json` by `install`.

## Goals / Non-Goals

**Goals:**

- A proposal that cannot be stored is recorded in the session's status and named by the next
  projection; the hook still never blocks a turn.
- A prompt reads the words ledger once, and a turn end reuses the read it already made when the
  ledger has not changed under it.
- The JSON depth check matches strings at the regex engine's speed with the same limit, error
  and decisions.
- One owner for the words identity key.
- No shipped code path that logs events instead of delivering the record.

**Non-Goals:**

- The judge's `last_restated` read at a judged turn end (questions and words read once per judged
  turn); `_criteria()` re-reading its TOML on each call; the atomic write of `declared.json`;
  the other small edge items the audit left out.
- Any change to ledger formats, record grammar, configuration or the projection's wording
  beyond the one new failure sentence.
- Backfilling status files written before this change.

## Decisions

### 1. A proposal that cannot be stored is named in the session's status

`propose` returns `str | None`: `None` when there was nothing to store, when the entry was
stored, and when the same message already has a proposal entry (`RewrittenWords` — a repeated
Stop keeps the first entry, which the `delivery` spec already requires); otherwise a one-line
description of the error. `handle` writes that text into the session's status file as
`proposal_error` beside `proposal_failed_at`, keeping the `done` state and fields `_update`
wrote, and `_status_line` appends one sentence to whichever line it renders (`done`, `failed`,
`running` or an unreadable status), so a proposal lost in an update that failed for another
reason is still named. `_write_json` and `_status_path` stay in `hook.py`, the status file's one
writer; `judge.py` does not import `hook.py`. The sentence says "the judge's proposal" because
every entry `propose` writes is a `proposal` entry (an abstention is one whose answer names
`ambiguous`); `proposal_failed_at` records when the write failed for a person or tool reading the
status file.

Alternative: raising the error into `_update` would mark a successful ledger update as failed,
and its line says quotes are checked against the words stored before an update that did store
them. A separate status file would be a second owner of the same session's outcome. Both are
rejected.

### 2. One read of the words ledger per event

The parsed rows become an optional keyword argument: `verify_quotes(items, words_path, *,
words=None)`, `compute(words_path, questions_path, readings_path, *, words=None)`,
`project(..., *, budget=None, now=None, words=None)`, and in `delivery/review.py`
`words_by_identity(path, *, words=None)`, `accepted_cards(record, *, words=None)`,
`accepted_waiting(record, *, words=None)`. Without it each reads the ledger as before, so every
existing caller keeps its signature. `hook._context` reads `entries(ledgers / "words.jsonl")`
once and passes the list to `project` and to `accepted_waiting`; inside `project`, the same list
feeds `verify_quotes` and `compute`.

For the turn end, `store_words` reads `_committed(path)` once (entries with their line hashes
and the committed byte length) and passes it to `append(..., seen=(entries, size))`. After
taking the lock, `append` reuses `seen` only when the head still pins the same line count and
last-line hash and the file is at least as long as `size`; otherwise it calls `_committed`
again. A concurrent append changes the head, so the second writer re-reads. `append` refuses
`seen` together with `prepare`, whose batch must be decided under the lock from the committed
entries. Bytes after the committed lines are handled by the existing tail code with the same
`size`.

Redaction stays outside the lock. A `prepare` callback that classified and scanned the turn's
texts would hold the exclusive lock across the `gitleaks` subprocess (tens to hundreds of
milliseconds, longer at its timeout), and every other process waits at most
`[ledger] lock_wait_seconds` (5 s) for the same lock. A cache keyed by file time is rejected:
it would be a second source for ledger content beside the head.

### 3. The depth check matches whole strings

`reading._refuse_past_the_limit` scans the text with one compiled pattern,
`r'"(?:\\.|[^"\\])*(?:"|\\?\Z)|[\[\]{}]'` with `re.DOTALL`: a token that starts with `"` is a
whole string that runs to its closing quote, or to a lone trailing backslash and the end of the
text; every other token is one bracket. Depth rises on `[` and `{`, falls on `]` and `}`, and
raises `NestedTooDeep` at the first level past `MAX_DEPTH`. This is the decision of the
character loop it replaces: an escape consumes the next character, a bracket inside a string or
an unterminated string does not count, and `json.loads` still decides whether the rest is valid
JSON.

### 4. The proposals command reuses the words index

`cli._proposals` builds `texts` from `review.words_by_identity(words)` (the path already exists
and is imported in the same function) instead of repeating the five-tuple. The identity of a
stored word has one owner.

### 5. Retire the Codex delivery-check plugin

Removed: `adapters/codex/` (`deliver.py`, `hooks/hooks.json`, `.codex-plugin/plugin.json`),
`.agents/plugins/marketplace.json`, `tests/test_codex_delivery_hook.py`, and `adapters` from the
coverage source list (the remaining adapter, `adapters/claude-code`, carries no Python). The
Codex delivery path is `symphron hook codex`, which `install` writes into `~/.codex/hooks.json`.
No spec requirement names the plugin, so no other delta is needed.

## Risks / Trade-offs

- `append(..., seen=...)` trusts a prior verified read only while the head pins it; any append
  in between changes the head and forces a fresh read. A hand edit that kept the head unchanged
  is already a ledger fault the next full read reports.
- A failure note is added to the session status by an unlocked read and replace; a concurrent
  Stop that replaces the same status in between could drop the note, which changes only the
  wording of the next projection, never the ledgers.
- Passing `words=` means a caller could pass rows read earlier; only `hook._context` passes them,
  from the same delivery.
- The speed figures come from synthetic ledgers on this host; the real gain tracks ledger size.
- A person who had installed the local marketplace plugin from a checkout loses its check line;
  it projected nothing and the guides never described it.

## Migration Plan

None: ledgers, records and configuration are unchanged. Status files written before this change
have no `proposal_error` and read as before.

## Independent review of this Change (12-16)

A reviewer that had not seen the change read `6eb990f..d85c736` against this design on the
committed worktree, ran the suite (743 tests) and the spec check (9/9), confirmed the one-read
and proposal tests fail on the base source, and stress-tested `append(..., seen=...)` with eight
processes (320 unique entries, intact chain). Verdict: healthy; fix findings 1 and 2 before the
archive. Its findings and their answers:

- **1. The depth check differed from the old loop on an unterminated string ending in a lone
  backslash** (it was counted as a string end, so later brackets counted). Fixed: the string
  alternative now ends at `"` or at an optional trailing backslash before the end of the text
  (`\\?\Z`); a test covers `'"' + "[" * 10000 + "\\"` raising `JSONDecodeError`.
- **2. A failed proposal was not stated when the update also failed.** Fixed: `_status_line`
  appends the proposal sentence to whichever state line it renders; a test covers a `failed`
  status carrying `proposal_error`.
- **3. The failure note is an unlocked read and replace of the session status.** Recorded under
  Risks: a concurrent Stop could drop the note, which changes only the next projection's wording.
- **4. `seen` skips re-verifying the internal chain.** The head pins the line count and last
  hash; a middle edit that keeps them is a ledger fault the next full read reports. `append` now
  refuses `seen` with `prepare`, with a test.
- **5. The sentence says "proposal" for a failed abstention, and `proposal_failed_at` is never
  read.** Kept: every entry `propose` writes is a `proposal` entry, and the timestamp records
  when for the status file's readers (see Decision 1).
- **6. `view.py`'s `except` lost its parentheses.** Reverted, then `ruff format` (the
  repository's formatter, at the declared Python 3.14 target, which allows PEP 758's
  unparenthesized `except` clauses) restored it; the commit gate requires the formatter's
  output, so the one-line style change stays and is not a hand edit.
- **7. The `words` parameters were positional on the review helpers.** All three
  (`words_by_identity`, `accepted_cards`, `accepted_waiting`) now take `words` keyword-only.
- **8. Test gaps.** Added tests for findings 1, 2 and 4, and for `_note_proposal_failure` when
  the status cannot be written. The "another writer appended" test checks the fallback's result
  (three entries in chain order); the one-read claim is carried by the two tests that fail on the
  base source (`store_words` 2 reads → 1, hook prompt 3 reads → 1).
