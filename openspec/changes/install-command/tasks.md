## 1. The command

- [x] 1.1 Write failing tests for every scenario of the delta, on invented configuration files in temporary homes; done when each fails because the command is missing. Done 2026-12-08: `tests/test_install.py` failed on `ImportError` (no `symphron.install`), then passed (14 tests).
- [x] 1.2 Add `src/symphron/install.py` and the `install` subcommand in `cli.py`: plan, apply, uninstall, check, the run manifest, atomic writes and rollback; done when the whole suite passes. Done 2026-12-08: 374 tests pass; ruff `E,F,B,I,UP` and `ethos lane format --check` pass.
- [x] 1.3 Run the plan against this host (read-only) and read its report against the three configuration files; done when the plan changes no file and names each agent's state. Done 2026-12-08: SHA-256 of the four configuration files unchanged; the report names claude-code, codex and hermes and their missing entries.

## 2. Close

- [x] 2.1 `openspec validate --all --strict` passes and the change is archived into `openspec/specs/`. Done 2026-12-08: 6 items pass (0 failed) on head 4127172; the full proof of that head is `prove: proven` with all ten gates passing, and `ethos lane archive-change` follows in the same lane.
