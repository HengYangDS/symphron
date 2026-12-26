## Why

An independent review of the archived `fourth-audit-fixes` change found six behavior defects and
four smaller ones in its own fixes: an old-cursor replay restarted from byte 0 on every
deadline-interrupted read, re-seeded a held question so the answer logged it twice, and left
0.10.5-shaped cursors without question marks; Hermes `_said` compared displayed text but could
return the steer wrapper; `_typed_user_turn` did not recognize queued prompts; `plan` and `apply`
disagreed on non-canonical reply-form blocks; `SessionStart` cleared held state before refusing a
non-text `source`; `--json` before the command was refused; an unhashable key value escaped the
ledger key guard; and a duplicate `out is None` check remained.

## What Changes

- Extraction: cursor replay persists its progress and walker state, resumes without moving the
  offset backward, never seeds held state when replaying from the start, and rebuilds question
  marks for 0.10.5-shaped cursors; Hermes chooses and labels a steer by the displayed wrapper;
  queued attachment prompts count as typed prompts for finishing held questions.
- Install: `plan` compares a reply-form block with `_with_block`, as `apply` does.
- Delivery and CLI: a malformed `SessionStart` source is refused before held state is forgotten;
  `--json` is accepted before the command as well as after it.
- Record and screen: an unhashable committed key value raises `LedgerFault`; the duplicate
  `out is None` check is removed.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None; the behavior is the same as `fourth-audit-fixes` stated.

## Impact

Only `src/symphron/extraction`, `src/symphron/install`, `src/symphron/delivery`,
`src/symphron/record`, `src/symphron/screen`, `src/symphron/cli.py` and their tests change.
