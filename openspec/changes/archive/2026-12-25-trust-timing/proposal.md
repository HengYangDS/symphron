## Why

The full proof of `second-audit-fixes` failed once on an existing timing test, and the two Codex
trust timing tests failed in about one run in five while the host was under load:

- `test_a_silent_codex_is_stopped_at_the_deadline`
- `test_a_child_that_ignores_sigterm_is_killed_within_the_deadline`

Both tests mock `DEADLINE` to 1 second. The fake Codex they run is a Python script that on start
spawns a child Python process and writes `seen.json` with both process ids. Under load the fake
does not finish that start within 1 second; the check stops it at the deadline before `seen.json`
exists, and the test fails reading `seen["pid"]` while the behaviour under test is correct.

## What Changes

- Both tests mock `DEADLINE` to 5 seconds, so the fake has time to start its child before the
  deadline expires, and they derive the expected message and the elapsed bound from that value.
- The elapsed-time bounds allow the deadline plus the stop step's own two-second grace.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Only test timing changes; no requirement text changes, so `.openspec.yaml` sets
`skip_specs: true`.

## Impact

`tests/test_install_trust.py` only. No production code changes.
