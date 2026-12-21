## Why

`0.6.2` was released on 2026-12-19. Since then the accepted branch has gained eight Changes
that a person installing or using symphron notices: `destinations`, `items-ledger`,
`restatement-text-binding`, `projection-applicability`, `claude-code-unclassified-origin`,
`items-render-field-order`, `convention-from-product` and `screen-surface`. Two test-only
Changes, `positive-contracts` and `selection-equality`, add no entry. A person who installs
from a tag still receives `0.6.2`.

## What Changes

- `VERSION` reads `0.7.0`.
- `CHANGELOG.md` holds a `[0.7.0]` section dated 2026-12-21 with what a person would notice
  from those Changes. `[Unreleased]` stays empty.
- After this change lands, the accepted head is released under the signed tag `v0.7.0` and
  published to the one declared peer.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The release follows the existing `publication` requirements.

## Impact

- `VERSION` and `CHANGELOG.md` only. The supported Python range, `>=3.14,<3.15`, does not
  change.
