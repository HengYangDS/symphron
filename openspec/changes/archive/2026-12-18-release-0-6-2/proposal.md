## Why

`0.6.1` was released on 2026-12-18. Since then the accepted branch has gained the
`toolchain-pin-and-docs` Change, which a person reading the guides or setting up the
repository notices, and the `coverage-sweep` Change, which adds tests only. A person who
installs from a tag still receives `0.6.1`.

## What Changes

- `VERSION` reads `0.6.2`.
- `CHANGELOG.md` holds a `[0.6.2]` section dated 2026-12-19 with what a person would notice
  from `toolchain-pin-and-docs`. `[Unreleased]` stays empty.
- After this change lands, the accepted head is released under the signed tag `v0.6.2` and
  published to the one declared peer.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The release follows the existing `publication` requirements.

## Impact

- `VERSION` and `CHANGELOG.md` only. The supported Python range, `>=3.14,<3.15`, does not change.
