## Why

Since `0.7.1` one Change that a person notices has landed in this lane, `deliver-at-session-starts`:
Claude Code and Codex sessions receive the projection when they start and only what is new
afterwards, and the projection gives up decisions before open work. A person who installs from a tag
still receives the projection on every prompt.

## What Changes

- `VERSION` reads `0.8.0`.
- `CHANGELOG.md` holds a `[0.8.0]` section dated 2026-12-23. `[Unreleased]` stays empty.
- After this change lands, the accepted head is released under the tag `v0.8.0`, published to the one
  declared peer, and given its release page.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The release follows the existing `publication` requirements.

## Impact

- `VERSION` and `CHANGELOG.md` only. The supported Python range, `>=3.14,<3.15`, does not change.
