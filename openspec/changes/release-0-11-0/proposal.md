## Why

Three Changes have landed since `0.10.6`: `fifth-audit-fixes`, `fifth-audit-proof-fixes` and
`withdraw-ledger-entry`. A person who installs from a tag still has none of them.

## What Changes

- `VERSION` reads `0.11.0`.
- `CHANGELOG.md` holds a `[0.11.0]` section dated 2026-12-27. `[Unreleased]` stays empty.
- After this change lands, the accepted head is tagged `v0.11.0` at once and published to the
  one declared peer with its release page.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The release follows the existing `publication` requirements.

## Impact

- `VERSION` and `CHANGELOG.md` only. The supported Python range, `>=3.14,<3.15`, does not change.
