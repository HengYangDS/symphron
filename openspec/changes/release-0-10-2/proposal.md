## Why

Since `0.10.1` two changes a person notices have landed in this lane. `symphron install --apply` now
writes the `symphron-record` and `symphron-closeout` skills, and a session record holding a turn the
client started itself (`origin.kind` = `auto-continuation`) is read again instead of stopping the
update. A person who installs from a tag still has neither.

## What Changes

- `VERSION` reads `0.10.2`.
- `CHANGELOG.md` holds a `[0.10.2]` section dated 2026-12-24. `[Unreleased]` stays empty.
- After this change lands, the accepted head is tagged `v0.10.2` at once. It is published to the one
  declared peer, and given its release page, as the release Change of `0.10.1` was.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The release follows the existing `publication` requirements.

## Impact

- `VERSION` and `CHANGELOG.md` only. The supported Python range, `>=3.14,<3.15`, does not change.
