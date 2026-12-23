## Why

Since `0.8.0` one Change that a person notices has landed in this lane, `lean-projection`: each item is
one line, words that do not tell keep their reading, and one item can be printed in full. A person who
installs from a tag still receives every item on two lines, and loses items to the client's limit.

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
