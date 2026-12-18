## Why

`0.6.0` was released on 2026-12-17. Since then the accepted branch has gained the audit-plan
fixes from W1–W6: record and config reading, install and hook editing, extraction cross-read
pairing, ledger state rules, documentation corrections, and test coverage. A person who installs
from a tag still receives `0.6.0`.

## What Changes

- `VERSION` reads `0.6.1`.
- `CHANGELOG.md` holds a `[0.6.1]` section dated 2026-12-18 with what `[Unreleased]` held.
  `[Unreleased]` is left empty.
- After this change lands, the accepted head is released under the signed tag `v0.6.1` and
  published to the one declared peer.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The release follows the existing `publication` requirements.

## Impact

- `VERSION` and `CHANGELOG.md` only. The supported Python range, `>=3.14,<3.15`, does not change.
