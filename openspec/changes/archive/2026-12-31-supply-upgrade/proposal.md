## Why

The owner asked on 2026-12-25 and again on 2026-12-30 that every governed repository's pinned
third-party supply move to its latest stable release (C-48). symphron's `uv.lock` still holds
coverage 7.18.0 while 7.18.1 has been published past the 24-hour release age (R-1).

## What Changes

- `uv.lock`: refresh to the latest admitted release, moving coverage 7.18.0 → 7.18.1.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

`uv.lock` only. No runtime behaviour, API or toolchain pin changes.
