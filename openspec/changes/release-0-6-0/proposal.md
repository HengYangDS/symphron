## Why

`0.5.0` was released on 2026-12-16. Since then the accepted branch has gained the audit fixes:
secrets are redacted before they reach a judge or a ledger, an update no longer loses words or
stops on a pattern, records and installer files are checked and restored safely, and the old
plugins are removed. A person who installs from a tag, as the guide says, still receives `0.5.0`.

## What Changes

- `VERSION` reads `0.6.0`.
- `CHANGELOG.md` holds a `[0.6.0]` section dated 2026-12-17 with what `[Unreleased]` held.
  `[Unreleased]` is left empty.
- After this change lands, the accepted head is released under the signed tag `v0.6.0` and
  published to the one declared peer.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The release follows the existing `publication` requirements.

## Impact

- `VERSION` and `CHANGELOG.md` only. The supported Python range, `>=3.14,<3.15`, does not change.
