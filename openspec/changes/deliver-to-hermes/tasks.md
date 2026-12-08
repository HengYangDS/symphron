## 1. The hook entry

- [x] 1.1 Write failing tests for every scenario of the delta, on invented payloads, a temporary record and a temporary Hermes store; done when each fails because the entry is missing. Done 2026-12-08: `tests/test_hook_hermes.py` failed on `ImportError: cannot import name 'handle_hermes'`, then passed.
- [x] 1.2 Add `handle_hermes` in `hook.py` and `symphron hook hermes` in `cli.py`, sharing the record lookup, the update and the projection with the Claude Code path; done when the whole suite passes. Done 2026-12-08: 347 tests pass; ruff `E,F,B,I,UP` as the gate selects them passes.
- [x] 1.3 Run the installed command against this host's Hermes store for a session that is not listed; done when it prints nothing, exits 0, and writes no log. Done 2026-12-08: with a temporary listed record and this host's store, exit 0, no output, no ledger file.

## 2. Close

- [x] 2.1 `openspec validate --all --strict` passes and the change is archived into `openspec/specs/`. Done 2026-12-08: validation passed (6 items) and the full proof of head c8b57ad is `proven`; the archive follows in its own commit.
