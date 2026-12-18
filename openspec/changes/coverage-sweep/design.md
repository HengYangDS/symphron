# Design

## Context

W6.2 deferred coverage items. Each item is re-read against the current code and test
suite before a test is written. The dead `install/check.py:139-148` branch was removed
by W3.10 and needs no test.

## Goals / Non-Goals

**Goals:**

- Every deferred branch has a test that fails when the branch is removed or changed.
- Tests use invented fixtures and the existing unittest helpers.

**Non-Goals:**

- No source change, specification delta or documentation change.
- Refactoring the near-duplicate `JudgeCase` and `HookCase` setup: it is not a defect
  and changes no behavior; it stays out of this sweep.

## Decisions

### Tests written from the spec and the declared messages

Each test names one branch or scenario, asserts the observable result, and lives beside
the existing tests for that module. Assertions come from the specification scenario or
the declared fault message, not from whatever the code happens to print. A test that
fails against the current code is a defect finding: stop, record it, and decide its fix
before continuing.

### Answers to the independent review

- The command tests that a refusal guards run against the invented home and records
  folder, and assert that no file and no install run changed, so a broken refusal fails
  the test without touching the real home.
- The lint named in task 2.1 is the proof's own: the `static` gate runs the Ruff that
  ETHOS ships with its rules `E,F,B,I,UP` at line length 100, and the `source-format`
  gate runs its formatter. Another Ruff with other rules is not this repository's check.
- `_with_block`, `_without_block` and `_answer_from` are tested directly: reversed
  markers and a JSON value that is not an object reach them only through a new stub mode
  or a crafted file, and the module-handle imports pass the package shape test.

## Risks / Trade-offs

- A test that mirrors a bug would freeze it; this is why each assertion is taken from the
  spec scenario or the declared message.
