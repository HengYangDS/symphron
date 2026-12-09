## 1. The trust reader

- [ ] 1.1 Write failing tests for every scenario of the delta, on invented allowlists, configuration files and a fake `codex` executable in temporary homes; done when each fails because the reader is missing.
- [ ] 1.2 Implement `trust.py`, the `hooks_auto_accept` reader, and the check's report and text output; done when the whole suite passes.
- [ ] 1.3 Run the check on this host; done when Codex's three entries and Hermes's two are reported with the states that Codex's `hooks/list` and Hermes's allowlist hold, and no agent file, allowlist or trust store changed.

## 2. Close

- [ ] 2.1 `openspec validate --all --strict` passes and the change is archived into `openspec/specs/`.
