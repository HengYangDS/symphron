## Why

The skills-consistency audit of 2026-12-25 reported `symphron-record` and `symphron-closeout` in
`~/.claude/skills`, `~/.codex/skills` and `~/.hermes/skills` as unmanaged. They are written by
`symphron install --apply`, hold the text of the running command, and are replaced on upgrade and
removed on uninstall. After aligning with the skills-management session, `agent-skills` `STANDARD.md`
now gives product-bundled skills written by the product's own installer (Symphron, Hindsight) their
own channel: the installer owns the folders it writes into each harness root, the library neither
duplicates nor deploys them, and the audit accepts the finding by that owner. Symphron's guide does
not yet state that ownership.

## What Changes

- The English and Chinese guides state, where they describe the installed skills, that Symphron's
  installer owns those two folders: no skills manager or other tool deploys, duplicates or edits
  them, and a later `symphron install --apply` replaces them with the running command's text.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The guides document the install behaviour of the existing delivery capability; no requirement
changes, so `.openspec.yaml` sets `skip_specs: true`.

## Impact

`docs/en/guide.md` and `docs/zh/guide.md` only; no code, file layout or output changes.
