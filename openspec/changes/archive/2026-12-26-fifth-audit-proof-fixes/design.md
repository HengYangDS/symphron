## Context

`registry.local_time` converts a UTC hook stamp to the host's local time. The test asserted the
UTC date appears in the converted string, which fails between local midnight and UTC midnight in
a positive-offset zone. The proof ran at 00:44 local (+08), UTC still 26 Dec.

## Goals / Non-Goals

**Goals:** the test checks the same instant in local time and passes at any hour.

**Non-Goals:** no change to `registry.local_time` or its callers.

## Decisions

- Compute the expected local text in the test with `datetime.fromisoformat` and `astimezone()`,
  exactly as the contract states, and compare equal.

## Risks / Trade-offs

- None: the assertion becomes time-independent.
