## Why

The paradigm judges the grant's public entry: once `LICENSE` is tracked, the public entry must link it. The first release carries the MIT grant in `LICENSE` and `README.md` does not link it, so the full proof stops on `repository_paradigm_license_entry:README.md` and the first release cannot land.

## What Changes

- `README.md` gains a License section whose link resolves to `LICENSE`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `publication`: the public entry links the grant the repository distributes under.

## Impact

Edited `README.md` only. The proof's paradigm check reads it; nothing else changes.
