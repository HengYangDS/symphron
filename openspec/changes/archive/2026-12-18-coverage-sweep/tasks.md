## 1. Tests

- [x] 1.1 Add Hermes extraction tests: client-marked control row, malformed clarify
      payloads, branch cycle; done when each passes and fails on its branch removed.
- [x] 1.2 Add question and record-secret tests: record waiting on two control calls,
      question store stopped at its deadline, scanner failure, `redacted_matches` edges.
- [x] 1.3 Add a Codex hook test for an unreadable transcript line.
- [x] 1.4 Add review measure tests: waiting abstentions and the median of an even count.
- [x] 1.5 Add record configuration validation fault tests.
- [x] 1.6 Add judge tests: non-object answer and deadline before the judge runs.
- [x] 1.7 Add install tests: block helpers on a non-empty file, human-readable `--apply`
      and `--uninstall` output, and registry CLI error paths.

## 2. Verification

- [x] 2.1 Run the suite, `ethos prove --readiness` (its `static` and `source-format`
      gates run ETHOS's Ruff), strict OpenSpec validation and `ethos lane format --check`;
      done when all pass.
