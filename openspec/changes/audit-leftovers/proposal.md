## Why

The 2026-12-16 audit raised five findings, and its `audit-fixes` Change fixed those and left the
audit's smaller items in its Non-Goals. They are still in the code: a judged Claude Code turn end
reads the question and words ledgers again after it has just stored them, and storing questions
reads its ledger twice; the criteria TOML is parsed on every extraction call; the adoption note
`declared.json` is written in place instead of in one step; the projection's budget estimate is
three characters short of what it renders, so a projection that could fit by cutting can still be
reported as over budget; a configured record path holding a NUL byte raises a bare `ValueError`
instead of a configuration fault, and a payload's working directory holding one does the same; and
a Claude Code session record whose cursor is at the file's end is taken as unchanged without
checking that its last line still hashes the same.

## What Changes

- A judged Claude Code turn end reads the words ledger and the question ledger once each: the
  stores hand the judge's restatement lookup the entries the ledger holds after their append, and
  storing questions reuses its own committed read under the lock.
- The criteria TOML is parsed once per process.
- `declared.json` is replaced in one step through a scratch file beside it.
- The projection's fixed-length estimate is computed from the same four lines the renderer joins,
  so an exact fit is measured exactly.
- A configured path or payload directory holding a NUL byte is reported as an unusable value — a
  configuration fault for the one, no directory for the other — rather than raising `ValueError`.
- A Claude Code record whose cursor is at the file's end has its last line's hash checked; a last
  line rewritten in place at the same length is read again from the record's start.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Each change brings the code to a requirement the specs already state — the record rewritten
since the last update, the configuration that cannot be used, the projection that keeps within its
budget — or leaves observable behavior unchanged.

## Impact

- Code: `src/symphron/delivery/judge.py`, `src/symphron/delivery/hook.py`,
  `src/symphron/record/record.py`, `src/symphron/record/view.py`,
  `src/symphron/record/registry.py`, `src/symphron/record/config.py`,
  `src/symphron/extraction/extraction.py`, `src/symphron/extraction/questions.py`,
  `src/symphron/extraction/incremental.py`, `src/symphron/extraction/__init__.py`, `CHANGELOG.md`.
- Tests: `tests/test_judge_reads.py`, `tests/test_hook_cursor.py`, `tests/test_criteria_read.py`,
  `tests/test_record_declare.py`, `tests/test_config_paths.py`, `tests/test_view.py`.
- No new dependency, no configuration change, no ledger or record format change.
