## Why

A second audit of 0.10.3 on 2026-12-25 found three defects.

- `install/inspect.py`'s `_commands` skips any hook entry that is not an object with a string
  `command`. When another agent's hooks file carries such an entry, `plan` reports the file as
  `present` with every Symphron event `missing`, and `apply` writes the five Symphron entries
  beside the broken one instead of refusing the file. A hook entry the installer cannot read
  stops the whole file, as an unreadable document already does.
- `mise run check` verifies the lock, runs the suite and validates the specifications, but runs
  no static lint. The repository has no pre-commit configuration, and the ETHOS hook installed
  by `core.hooksPath` checks formatting only, so a lint finding reaches a commit unchecked.
- The guides for the prompt path do not say that a trailing `:line` or `:line:column` is removed
  before the path is resolved, although 0.10.3 added that behavior and the record specification
  states it.

## What Changes

- `_commands` raises `InstallFault` for a hook entry that is not an object with a string
  `command`, so `plan` reports the file unreadable, `check` reports it unreadable and `apply`
  refuses to write the file.
- The mise toolchain pins `ruff`, and `mise run check` runs it with the rule set of the ETHOS
  static gate before the suite. The toolchain specification states the lint step, and
  `CONTRIBUTING.md` says `check` includes it.
- `docs/en/guide.md` and `docs/zh/guide.md` say that a trailing `:line` or `:line:column` is
  removed from a path named in the prompt.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `toolchain`: a requirement states that `mise run check` runs the static lint with the locked
  `ruff`.

## Impact

`src/symphron/install/inspect.py`, `.config/mise/config.toml`, `.config/mise/mise.lock`,
`CONTRIBUTING.md`, `docs/en/guide.md`, `docs/zh/guide.md`, `openspec/specs/toolchain/spec.md` and
their tests. No command, output text, file name or ledger format changes.
