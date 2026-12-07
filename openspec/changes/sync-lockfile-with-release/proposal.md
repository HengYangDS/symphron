## Why

`pyproject.toml` and `VERSION` read `0.1.0`, but `uv.lock` still records `0.0.0` for the project. The proof's behavior gate syncs its environment with `uv sync --locked --offline`, which refuses a lockfile that disagrees with the manifest, so the full proof stops at `quality_behavior_test_environment_sync_failed` and the first release cannot land.

## What Changes

- `uv.lock` records project version `0.1.0`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `publication`: the released version appears in the lockfile as well.

## Impact

Edited `uv.lock` only.
