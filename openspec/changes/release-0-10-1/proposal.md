## Why

Since `0.10.0` two Changes that a person notices have landed in this lane. `answer-an-offer-once` keeps a
later "Yes" from approving what was refused when a session's history is written again.
`let-the-naming-record-serve` gives a session back its record when another record's scope covers it. A person
who installs from a tag still has both faults.

## What Changes

- `VERSION` reads `0.10.1`.
- `CHANGELOG.md` holds a `[0.10.1]` section dated 2026-12-24. `[Unreleased]` stays empty.
- After this change lands, the accepted head is tagged `v0.10.1` at once. It is published to the one declared
  peer, and given its release page, when the person says so.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The release follows the existing `publication` requirements.

## Impact

- `VERSION` and `CHANGELOG.md` only. The supported Python range, `>=3.14,<3.15`, does not change.
