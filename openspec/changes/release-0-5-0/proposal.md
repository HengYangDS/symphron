## Why

`0.4.0` was released on 2026-12-14. Since then the accepted branch has gained a judge sidecar and
its terminal review, updates whose cost follows the turn, a status report that names the items a
record cannot act on, and a Claude Code criteria row without which plugin commands stopped every
update. A person who installs from a tag, as the guide says, still receives `0.4.0`.

## What Changes

- `VERSION` reads `0.5.0`.
- `CHANGELOG.md` holds a `[0.5.0]` section dated 2026-12-16 with what `[Unreleased]` held, plus the
  two user-visible changes it did not name: the status report's item defects and the plugin
  command's class. `[Unreleased]` is left empty.
- After this change lands, the accepted head is released under the signed tag `v0.5.0` and published
  to the one declared peer.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The release follows the existing `publication` requirements.

## Impact

- `VERSION` and `CHANGELOG.md` only. The supported Python range, `>=3.14,<3.15`, does not change.
