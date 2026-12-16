## Why

On 2026-12-16, five of the repository's seventeen full proofs proved heads that changed no source or
test file. The heads moved because a task list carried its own full proof or landing as a task, and
because a Change was archived after its proof. Three more proofs were queued while a gate that
finishes in seconds was failing. The installed command also ran older code for six hours after a
landing, because nothing asks for a reinstall. The task rule in `openspec/config.yaml` already forbids
part of this, and nothing in `AGENTS.md` names the fast check or the reinstall.

## What Changes

- `openspec/config.yaml` names the full proof among the lifecycle steps a Change never records as a
  task, and states their order: archive, then one full proof of the archived head, then land.
- `openspec/config.yaml` loses the two rules that repeat a neighbour word for word in meaning.
- `AGENTS.md` names, under "Commands", the readiness run before a full proof and the reinstall after
  a landing that changes `src/`.
- Nothing in the package, its behavior, its tests or its version changes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. These are rules for the agents that change the repository, not behavior of the package.

## Impact

- `openspec/config.yaml` and `AGENTS.md` only.
