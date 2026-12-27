## Context

`append` in `record/record.py` builds `_Committed(path, committed, kind)` from the ledger's
committed entries and calls `settle` for each entry of the batch. Entries it accepts are
collected in `new` and written, but not indexed, so a later entry of the same batch sees only the
committed ledger. The review of `own-entry-identity` found that the old `append` put each
accepted entry into its identity map, so batch repeats were present or `RewrittenWords`.

## Goals / Non-Goals

**Goals:** settle entries within one batch as committed entries; reject misused `append`
arguments instead of ignoring them; keep the strict `kind` comparison for words.

**Non-Goals:** no change to the ledger format, to the settle rules against committed entries,
or to any caller.

## Decisions

- **Batch index:** `_Committed.add(entry)` inserts by key, prefix and record exactly as the
  committed loop does; `append` calls it after `new.append(entry)`.
- **Arguments:** `append` raises `ValueError` when `kind` is given with `key` or `same`, and
  when `aliases` does not name one alias per entry.
- **Words comparison:** `_words_same` returns False when the stored row's `kind` is not
  `words`; the dead `word_matches` helper is removed.

## Risks / Trade-offs

- None known: the change restores behaviour the base commit had.
