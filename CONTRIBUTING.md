# Contributing

`AGENTS.md` states what this project is and the rules every change follows; read it first. This
file adds only how to set up a checkout and run the checks.

## Set up

```bash
mise install --locked
mise run bootstrap
```

`bootstrap` synchronizes the Python environment from `uv.lock`. The standard library is the only
runtime dependency.

## Check before you commit

```bash
mise run check
```

`check` verifies the lock, lints with the locked `ruff`, runs the suite and validates the
specifications. `mise run fix` regenerates the lockfiles from their manifests.

## Changes

A change to behaviour is described first in `openspec/changes/`, as a Change of its own, and is
archived into `openspec/specs/` when it lands. Commit subjects are conventional
(`feat(scope): …`) and every commit is signed.
