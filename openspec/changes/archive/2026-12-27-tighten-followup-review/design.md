## Context

`append` in `record/record.py` raised its new `ValueError`s after `os.open`, `_lock`, `prepare`
and the uncommitted-tail handling. `aliases` given without `kind`/`key` passed the length check
and was dropped. `tests/test_record_entry_identity.py` has `unittest.main()` before the
`BatchDuplicates` class appended later.

## Goals / Non-Goals

**Goals:** refuse misused arguments before any side effect; never ignore `aliases`; keep the
test guard at the end; close the small test and typing gaps.

**Non-Goals:** no change to entry identity, ledger format, or the acknowledgement rule.

## Decisions

- **Validation up front:** the `kind` with `key`/`same` check, the `aliases`-need-a-kind check
  and (when `prepare` is absent) the batch `aliases` length check run before `mkdir` and
  `os.open`; `kind` is built from `key` before the `aliases` check. With `prepare`, the length
  check stays after `prepare` because only it knows the batch.
- **Test guard:** `if __name__ == "__main__": unittest.main()` moves to the end of the file.
- **Small tidy:** destination and withdrawal tests updated, `indexed` typed `Sequence`, and
  `awaiting` calls `undestined(ledgers, indexed=indexed)` directly.

## Risks / Trade-offs

- None known; refusing earlier can only prevent a side effect.
