# Design

## Context

The classification sorted every `assertNotIn`, `assertFalse(... in ...)`,
`assertFalse(... .exists())`, `assertIsNone` and `assertNotEqual` under `tests/` into
three classes: reverse patch (an old name or a former wrong output is absent), boundary
(the effect of a refusal or a secret not stored), and legitimate absence (the specified
result is an absence, already asserted exactly).

## Goals / Non-Goals

**Goals:**

- No reverse patch remains: each is a positive equality or a closed set.
- No assertion that can never fail remains.
- A boundary check asserts the declared result: the exit status, the exact stored text, or
  the state left unchanged.

**Non-Goals:**

- No source change: an expected value is the accepted behavior, taken from the source's
  declared messages and the specification, not a new behavior.
- Legitimate absences stay: an empty list, `None` from a function documented to return
  `None`, a ledger that is not created, each a positive statement of the specified result.

## Decisions

- **The expected value is read from its owner.** A message comes from the source line that
  prints it, a field set from the code that writes the entry, a state from the state
  specification; a value is checked against that owner before it is written into a test, so
  a test never freezes a defect.
- **An unchanged file is an equality.** Where a refusal must leave a file as it was, the test
  compares the bytes or digest before and after, not one key's absence.
- **A retired name leaves the tests.** Where a test asserted that a retired flag, field or key
  is gone, the exact set that remains is asserted and the old name stays only in history.

## Risks / Trade-offs

- An exact expected text breaks on any wording change → that is the intent: the wording is
  the contract a person reads, and a change to it is a deliberate edit of the test.
