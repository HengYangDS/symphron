## Why

The Change `lifecycle-rules` rewrote one of the common rules that ETHOS's repository paradigm
requires at the head of `rules.tasks` in `openspec/config.yaml`, to name the full proof and the
order of archive, proof and landing. ETHOS refuses a full proof while a common rule is changed, so
the archived head of that Change could not be proven. The readiness run that `AGENTS.md` names as
the fast check before a proof passed on the same head, because it does not read the paradigm.

## What Changes

- `rules.tasks` in `openspec/config.yaml` keeps the common rule word for word and states the
  repository's own rule after it: the full proof is a lifecycle effect too, and its order on a Work
  Lane is archive, one full proof of the archived head, then land.
- `AGENTS.md` names the full proof's own preview as part of the fast check, since it reports the
  gaps the proof refuses before any gate runs.
- Nothing in the package, its behavior, its tests or its version changes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. These are rules for the agents that change the repository, not behavior of the package.

## Impact

- `openspec/config.yaml` and `AGENTS.md` only.
