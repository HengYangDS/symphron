## Why

Hermes is the one agent whose delivery entries `symphron install` does not write. Hermes keeps
them as YAML in `~/.hermes/config.yaml`; the standard library has no YAML writer, and the product
form forbids guessing a structure the command cannot read, so the earlier Change left them out and
`--check` reports Hermes as unsupported. Until they exist a person adds two entries by hand, which
is exactly the step the install command exists to remove.

The shape is small and stable: a top-level `hooks:` mapping whose events each hold a block list of
`command`/`timeout` entries. Hermes 1.0 keeps it (read 2026-12-09), and one foreign entry already
sits under `pre_llm_call`, so the writer must add beside it, not replace it.

## What Changes

- The install command's plan, apply, uninstall and check cover Hermes's two entries, `pre_llm_call`
  and `post_llm_call`, each the command `symphron hook hermes`.
- The entries are written by a narrow line editor that reads and edits only the `hooks:` block of
  the file; every other byte stays as it was, and a structure it cannot account for is refused with
  a line naming the file rather than guessed at.
- `--uninstall` removes only Symphron's entries and the event keys the run created.
- `--check` reports Hermes like the other agents; the "unsupported" line goes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `install`: the Hermes hook entries join the plan, apply, uninstall and check.

## Impact

- `src/symphron/install.py`: the edit and removal of the `hooks:` block, and the `check` line for
  Hermes.
- `tests/`: invented configuration files that hold a foreign entry, a missing event, a missing
  `hooks:` block, and a structure the editor must refuse.
- No change to the delivery command itself, to the reply-form block, or to the agents' trust
  settings; Hermes still requires the person to keep the entries it writes.
