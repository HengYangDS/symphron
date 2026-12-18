# Design

## Context

W6 is a sweep of the 2026-12-17 audit plan's test-truth items, applied after W1–W5. Each item
was re-read against the current test suite before any edit.

## Goals / Non-Goals

**Goals:**

- Every test in the suite makes at least one assertion.
- The `store_questions` redaction-mismatch path is exercised by a test that fails when the path
  is removed.

**Non-Goals:**

- T-S7–T-S16 and T-N17–T-N20 (`should`/`nice` coverage items): no known defect on a reachable
  path; deferred to a future sweep.
- No change to any source file, specification, or guide.

## Decisions

### W6.1 — assertion-free test

The test verifies that `cursor.as_dict()` returns a dict that serialises to JSON without raising.
The `json.dumps` call already checks that; the fix is to also assert that the result is a `str`.
One line added.

### W6.2 T-M4 — redacted question text differs on re-read

`store_questions` checks whether a question already in the ledger matches the new read through
`matches(known, entry)`. `matches` returns `False` when the redacted text's marks do not align
with the new text, meaning the question was stored with one redaction pattern but its new render
differs. That path falls into the `to_scan` list and the question is re-scanned and re-appended.

The test: store a question with a known redaction; then call `store_questions` again with a
version of the same question whose text differs from the stored redacted form; assert that it is
re-appended (added = 1, already = 0).

### W6.3 — W1–W5 test coverage confirmed

Confirmed from git log: every Change in W1–W5 added tests covering its behaviour; no behaviour
change in W1–W5 landed without a failing test first. No code change.

### W6.4 — known unproved boundaries

Listed from the retrospective; no code change:
- CH1: Codex/Hermes question log is by design absent; no test covers a real client question log.
- No real client ran the hooks end-to-end; the hook tests use invented records.
- Non-POSIX platforms untested.
- Sidecar `setsid` escape: the sidecar runs in a separate process group; not tested.
- Missing-PATH fallback line: the `shutil.which` fallback for a missing PATH is not tested.
- Wall-clock test bounds set to 1.0 s; flaky on a loaded host.
- No second full proof after landing W1–W5; each Change received exactly one proof.
- `~/.hermes/config.yaml` mtime 21:33:21 CST on the host is untraced.

## Risks / Trade-offs

- None: test-only change with no source modification.
