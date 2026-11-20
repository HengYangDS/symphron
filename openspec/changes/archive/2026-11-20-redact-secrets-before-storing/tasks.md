## 1. Redaction

- [x] 1.1 Write failing tests: a text with an invented token is stored with the token replaced by a mark and the rule named; a text without one is stored unchanged; a missing or failing scanner stores nothing; done when each fails.
- [x] 1.2 Add the redaction step to the words store; done when the whole suite passes.
- [x] 1.3 Run it on this host's real records into a temporary folder and compare the number of redacted places with gitleaks run separately on the same texts; done when the two agree and the note outside the repository records both. (Run 2026-11-20 19:55 on this session's 379 messages: 0 places redacted, and gitleaks run separately on the same texts found 0; the redacting path itself is shown by the tests on an invented token.)

## 2. Close

- [x] 2.1 `openspec validate --all --strict` passes and the change is archived into `openspec/specs/`.
