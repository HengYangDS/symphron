## Why

Since `0.9.0` two Changes that a person notices have landed in this lane. `store-every-ended-turn` stores
what was typed in a turn that failed or was interrupted. `serve-named-chats` lets a record serve the
person's private chats on WeChat and WeCom. A person who installs from a tag still loses the last turn of a
conversation that ends in an error, and has no record in those chats.

## What Changes

- `VERSION` reads `0.10.0`.
- `CHANGELOG.md` holds a `[0.10.0]` section dated 2026-12-23. `[Unreleased]` stays empty.
- After this change lands, the accepted head is released under the tag `v0.10.0`, published to the one
  declared peer, and given its release page.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The release follows the existing `publication` requirements.

## Impact

- `VERSION` and `CHANGELOG.md` only. The supported Python range, `>=3.14,<3.15`, does not change.
