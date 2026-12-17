## Why

The pre-commit gate refuses any file over 500 effective code lines. It has caught a test file twice
in two days, most recently `tests/test_record_in_force.py` on 2026-12-17 and `tests/test_hook.py` on
2026-12-16, while tests were being added near the end of the file. No test file is over the ceiling
today, but six hold 450 or more effective lines, so the next tests added to any of them will trip
the same gate.

## What Changes

- The six test files holding 450 or more effective lines are split by the job their tests cover, and
  the invented fixtures they share move to a helper module beside them.
- No test is renamed, removed or weakened; the suite runs the same test names as before.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The product's behaviour and its tests' assertions do not change.

## Impact

- `tests/` only: six existing test files become more files and two helper modules. No source file,
  specification, guide or package metadata changes.
