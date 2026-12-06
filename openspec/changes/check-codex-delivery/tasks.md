## 1. Delivery check

- [x] 1.1 Write failing tests that run the hook as Codex does (payload on standard input); done when they fail because the hook is missing.
- [x] 1.2 Add the hook, its definition and the plugin manifest; done when the tests pass under Python 3.12 and the hook runs under the system Python 3.9.
- [x] 1.3 Install the plugin through Codex's own commands with a backup of the configuration taken first; done when Codex's own hook listing shows this plugin's hooks as waiting for review. (A first install on 2026-11-19 was removed: Codex listed the plugin but not its hooks.) (2026-12-07, Codex 0.174.0: `codex plugin marketplace add` + `codex plugin add symphron@symphron-local`; the config diff added only `[plugins."symphron@symphron-local"]` and `[marketplaces.symphron-local]`. The client's own `hooks/list` shows both `session_start` and `user_prompt_submit` from `symphron@symphron-local:hooks/hooks.json` with `trustStatus=modified`; no record for their hashes exists under `~/.codex/.hook-trust`, so both wait for review.)
- [ ] 1.4 After the person trusts the hook, run one dedicated session in an enabled directory and record which events reached the model: every prompt, a resumed session, and after compaction; done when each is recorded as seen or not seen.
- [ ] 1.5 Change the hook's program only, then its version only, and record whether Codex asks for a new review each time.
- [ ] 1.6 Remove the plugin and the marketplace and compare the configuration with the backup; done when only expected differences remain.
