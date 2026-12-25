## Why

Five Changes have landed since `0.10.2`: `deepen-record-core`, `skill-installer-owner`,
`deepen-boundaries`, `audit-fixes` and `review-fixes`. A person who installs from a tag still has
none of them.

## What Changes

- `VERSION` reads `0.10.3`.
- `CHANGELOG.md` holds a `[0.10.3]` section dated 2026-12-25. `[Unreleased]` stays empty.
- After this change lands, the accepted head is tagged `v0.10.3` at once. It is published to the one
  declared peer, and given its release page, as the release Change of `0.10.2` was.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The release follows the existing `publication` requirements.

## Impact

- `VERSION` and `CHANGELOG.md` only. The supported Python range, `>=3.14,<3.15`, does not change.
