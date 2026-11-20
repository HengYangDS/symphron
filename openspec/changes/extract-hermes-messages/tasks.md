## 1. Extraction

- [x] 1.1 Write failing tests, on a store built by the test with invented rows, for every scenario of the spec delta; done when each fails because `extract_hermes` is missing.
- [x] 1.2 Add `criteria/hermes.toml` and `extract_hermes()`; done when the whole suite passes.
- [x] 1.3 Run it read-only on the real store outside the repository and compare its counts with an independent tally made in SQL; done when the two agree and the note outside the repository records both. (Run 2026-11-20: the first tally counted rows and agreed with the code at 200; counting distinct message identifiers showed 178 messages. Fixed test-first; both now give 178, and the store's files were unchanged by the run.)
- [ ] 1.4 Return replies given through Hermes's question control as control replies with their question; done when a test passes on a store whose rows were captured from a session made for this purpose.
- [ ] 1.5 Decide how a message repeated in a forked session is recorded once with its first session as its place; done when a test covers a fork.

## 2. Close

- [ ] 2.1 `openspec validate --all --strict` passes and the change is archived into `openspec/specs/`.
