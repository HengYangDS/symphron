## Context

`symphron.install.trust.DEADLINE` is 20 seconds for the exchange with Codex's app-server. The two
timing tests patch it to 1 second so the suite stays fast. The fake executable is a Python script
that, in the `silent` and `stubborn` modes, spawns a child Python process, records both pids in
`seen.json`, and then sleeps.

The tested behaviour is right in every failed run: `check` reports `unread: no reply within 1 s`
and stops the process group. What fails is the test's assumption that the fake can start, spawn
its child and write `seen.json` inside the mocked deadline. On 2026-12-25 under host load, the
test failed about one run in five at 1 second; a run of the normal full suite passed.

## Goals / Non-Goals

**Goals:** both tests pass reliably under load while still proving that `check` stops a silent
app-server and a child that ignores SIGTERM at the deadline.

**Non-Goals:** no change to `trust.py`, to the production `DEADLINE`, or to the fake's protocol.

## Decisions

- **Mock `DEADLINE` to 5 seconds in both tests.** The observed start takes milliseconds on an idle
  host, and the failures were at 1 second under load; 5 seconds leaves ample room and adds about
  eight seconds to the suite. The fake's own deadline remains far shorter than the production 20
  seconds.
- **Derive the expected message and the elapsed bound from the mocked value**, so the test text
  cannot drift from the value used.

## Risks / Trade-offs

- A host so loaded that starting two Python processes takes over five seconds still fails the
  test. That is the same class of failure but far rarer; a truly deterministic test would need a
  test seam in the production deadline that is not worth adding here.

## Migration Plan

None.
