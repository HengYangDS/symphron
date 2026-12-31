## Why

The independent review of `ninth-audit-fixes` (diff `1c76ae4..61e29f3`, report at
`build/evidence/ninth-audit-fixes/review.md`) found no Critical or Important findings and three
Minor ones, each with a concrete input and a wrong result: a turn holding one restatement bound
to a stored version and one unbound restatement skips typed rejection for the whole turn; a
manifest written before the symlink change has no `link` key, so uninstall treats a pre-existing
symlink as introduced after apply and reports `mismatch`; and a prompt token `src/...` strips to
`src/..`, which resolves to the session directory instead of `src`.

## What Changes

- Record state: a typed rejection adds every bound restatement's version even when another
  restatement in the same turn is unbound; confirmation keeps requiring every restatement bound.
- Install uninstall: only a manifest recording `"link": false` refuses a symlink present at
  uninstall; a manifest without the key (written before this change) keeps the old
  follow-the-link restore.
- Record view: a trailing `...` ellipsis is stripped as one run before the `..` parent guard, so
  `src/...` resolves to `src`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

Source and tests under `src/symphron/record/state.py`, `src/symphron/record/view.py` and
`src/symphron/install/install.py`, plus `tests/`.
