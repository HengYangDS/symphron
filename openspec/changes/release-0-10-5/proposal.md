## Why

Two Changes have landed since `0.10.4`: `third-audit-fixes` and `rebind-ethos-0-3-0-beta-1`. A
person who installs from a tag still has neither.

## What Changes

- `VERSION` reads `0.10.5`.
- `CHANGELOG.md` holds a `[0.10.5]` section dated 2026-12-26. `[Unreleased]` stays empty.
- After this change lands, the accepted head is tagged `v0.10.5` at once. It is published to the
  one declared peer, and given its release page, as the release Change of `0.10.4` was.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The release follows the existing `publication` requirements.

## Impact

- `VERSION` and `CHANGELOG.md` only. The supported Python range, `>=3.14,<3.15`, does not change.
