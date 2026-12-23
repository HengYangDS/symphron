## Why

Since `0.8.0` two Changes that a person notices have landed in this lane. `lean-projection` puts each item
on one line, keeps the reading of words that do not tell, and prints one item in full.
`records-as-clients-write-them` serves the conversations of Hermes 1.0 and reads three forms that kept
whole conversations out. A person who installs from a tag still loses items to the client's limit, and
receives and stores nothing in Hermes 1.0.

## What Changes

- `VERSION` reads `0.9.0`.
- `CHANGELOG.md` holds a `[0.9.0]` section dated 2026-12-23. `[Unreleased]` stays empty.
- After this change lands, the accepted head is released under the tag `v0.9.0`, published to the one
  declared peer, and given its release page.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The release follows the existing `publication` requirements.

## Impact

- `VERSION` and `CHANGELOG.md` only. The supported Python range, `>=3.14,<3.15`, does not change.
