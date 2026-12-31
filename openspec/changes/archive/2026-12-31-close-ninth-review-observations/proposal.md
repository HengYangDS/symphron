## Why

The independent review of `close-ninth-audit-review-notes` (diff `61e29f3..1767468`, report at
`build/evidence/close-ninth-audit-review-notes/review.md`) found no defects but left two
observations: a turn mixing a bound and an unbound restatement confirms no version, which the
design states is kept on purpose but no test pins; and a manifest written before the `link` key
still follows a symlink swapped in after apply, a stated trade-off.

## What Changes

- Pin with a test that a typed confirmation after a turn holding one bound and one unbound
  restatement confirms no version.
- Uninstall: a manifest without a `link` key refuses a symlink when the run created the file
  (`before_exists` false), reporting `mismatch` and leaving the link and its target untouched.
  An old manifest for a file that existed before the run keeps the follow-the-link restore,
  since a dotfiles link present before the run cannot be told from a swapped one; its test now
  asserts the target receives the backup bytes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

Source and tests under `src/symphron/install/install.py` and `tests/`.
