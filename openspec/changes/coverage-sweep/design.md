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

## Risks / Trade-offs

- A test that mirrors a bug would freeze it; this is why each assertion is taken from the
  spec scenario or the declared message.
