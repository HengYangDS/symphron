## 1. Tests

- [x] 1.1 Replace each reverse patch with the exact value or closed set; done when
      `rg -n "assertNotIn|assertFalse\(.* in " tests` lists no reverse patch.
- [x] 1.2 Replace the six assertions that can never fail; done when each new assertion fails
      against a scratch copy of the source with its branch broken.
- [x] 1.3 State refusal and redaction checks by their declared result: exit status, exact
      stored text or unchanged state.

## 2. Verification

- [x] 2.1 Run the suite, `ethos prove --readiness`, strict OpenSpec validation and
      `ethos lane format --check` on the changed files; done when all pass.
