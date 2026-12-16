## Why

The Change `common-task-rule` named the full proof's preview, `ethos prove --full` without
`--execute`, as part of the fast check before a proof ticket, and said to queue the ticket only once
it reports no gap. The preview always reports `full_proof_requires_execute`, so the rule as written
can never be met. `ethos status` reports the paradigm gap the readiness run misses, and nothing
else when the head is ready.

## What Changes

- `AGENTS.md` "Commands" names `ethos status` in place of the full proof's preview, beside the
  readiness run, as the check before a proof ticket.
- Nothing in the package, its behavior, its tests or its version changes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. These are rules for the agents that change the repository, not behavior of the package.

## Impact

- `AGENTS.md` only.
