## 1. The hook entry

- [ ] 1.1 Write failing tests for every scenario of the delta, on invented payloads, a temporary record and a temporary Codex transcript; done when each fails because the entry is missing.
- [ ] 1.2 Add `handle_codex` in `hook.py` and `symphron hook codex` in `cli.py`, sharing the record lookup, the update and the projection with the other two deliveries; done when the whole suite passes.
- [ ] 1.3 Run the installed command against this host's newest Codex transcript for a session that is not listed; done when it prints nothing, exits 0, and writes no log.

## 2. Close

- [ ] 2.1 `openspec validate --all --strict` passes and the change is archived into `openspec/specs/`.
