## 1. Hook

- [x] 1.1 Storing words scans only messages not stored yet; done when a test shows a second store sends nothing stored and unredacted to the scanner. (2026-11-21: 19.8 s to 0.01 s on this host's largest record.)
- [x] 1.2 Write failing tests for every delivery scenario, on invented records and a temporary symphron folder; done when each fails because the module is missing.
- [x] 1.3 Add `hook.py`, `cli.py`, the script entry and the plugin files; done when the whole suite passes.
- [x] 1.4 Run the hook entry on this session's real transcript into a temporary symphron folder, with the payloads Claude Code sends; done when the end-of-turn update and the prompt projection both succeed and their times are recorded. (2026-11-21, 163 MB record: first end-of-turn update 15.3 s, the next 2.2 s; projection 0.1 s, 3,982 characters, 17 shortened, none cut.)
- [x] 1.5 Have an independent seat on another model look for a turn the hook blocks, a failure it hides, or a session it serves wrongly, one round decided in advance; fix each finding test-first. (2026-11-21: 23 findings; 21 fixed test-first, 2 decided in the design.)
- [x] 1.6 Run the hook from an installed wheel on this session's real transcript into a temporary symphron folder; done when the end-of-turn update and the prompt projection both succeed from the installed command. (2026-11-21, the plugin's own commands with the installed wheel: first update 18.8 s, the next 2.7 s; projection 0.2 s, 3,902 characters, 18 shortened to their quotes, none cut.)
- [x] 1.7 Carry the change onto the released base: hatchling packaging with the command declared, the Claude Code requirements named apart from the Codex delivery check, every file inside the 100-column gate; done when the whole suite passes. (2026-12-08: 312 tests.)
- [x] 1.8 Have an independent reviewer that has not seen the change read the whole carried change for a turn the hook blocks, a failure it hides, a session it serves wrongly, or a behaviour lost in the carry; fix each finding test-first or decide it in the design. (2026-12-08: six findings. Four fixed test-first: a crash inside the first append, the scanner running past the update's limit, the question log stored unscanned, and stored redacted messages scanned before new ones. Two decided in the design: a faulty configuration is named to every session, and no wheel is built in the proof. 325 tests.)

## 2. Close

- [x] 2.1 `openspec validate --all --strict` passes and the change is archived into `openspec/specs/`. (2026-12-08: `openspec validate --all --strict` passes for the carried change; the archive is one commit after the proof.)
