## 1. Review fixes

- [x] 1.1 Write regression tests for resumable replay, held replay without duplicates, a
      0.10.5-shaped cursor, a refused steer copy, a queued prompt, a non-canonical block in plan,
      the refused start source, `--json` before the command and an unhashable key value.
- [x] 1.2 Fix the extraction, install, delivery, CLI, record and screen modules; done when the
      tests pass.

## 2. Verification

- [x] 2.1 Run the repository check; done when `mise run check` reports no failure.
- [x] 2.2 Run the readiness proof on the committed head; done when it reports pass.
