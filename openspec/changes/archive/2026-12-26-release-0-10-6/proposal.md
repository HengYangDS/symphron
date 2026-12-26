## Why

Two Changes have landed since `0.10.5`: `fourth-audit-fixes` and `fourth-audit-review-fixes`. A
person who installs from a tag still has neither.

## What Changes

- `VERSION` reads `0.10.6`.
- `CHANGELOG.md` holds a `[0.10.6]` section dated 2026-12-26. `[Unreleased]` stays empty.
- After this change lands, the accepted head is tagged `v0.10.6` at once and published to the
  one declared peer with its release page.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The release follows the existing `publication` requirements.

## Impact

- `VERSION` and `CHANGELOG.md` only. The supported Python range, `>=3.14,<3.15`, does not change.
