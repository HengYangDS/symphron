## Why

The 2026-12-24 product-form review settled what belongs in hooks and what belongs in skills: hooks
keep the invariants that must hold on every prompt (projection, verbatim capture of the person's
words, agreement matching, destinations, run receipts); two flows need judgement, steps and
branches and no hook can carry them: recording an instruction with its reading, and closing out
work against the record. Nothing in the product shipped those two flows, so every agent improvised
them, and no agent could tell which version of the guidance it had.

## What Changes

- The package ships two skills, `symphron-record` and `symphron-closeout`, as `SKILL.md` files
  with no scripts of their own; they call the `symphron` command.
- `symphron install` plans, writes, checks and uninstalls them for each agent present, under that
  agent's skills folder, beside the hook entries it already writes.
- `symphron install --check` compares each installed skill with the text of the running command,
  so a skill from another version is reported as different.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `install`: the two skills are planned, written, checked and uninstalled with the hook entries.

## Impact

- `src/symphron/skills/`, `src/symphron/install/`, their tests, both guides and `CHANGELOG.md`.
