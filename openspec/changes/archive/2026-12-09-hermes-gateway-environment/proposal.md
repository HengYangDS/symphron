## Why

Hermes runs its hooks in the Hermes gateway process, not in the shell a person types into, and the
gateway's own environment selects the folder that holds Symphron's records. A person who sets
`SYMPHRON_HOME` in a shell therefore does not move the folder the Hermes hooks read, and the
disagreement is silent: `install --check` reports the entries in place while the hooks find no
record. A real Hermes turn proved it — with the override set only in the CLI, the turn found no
record and answered NONE; with a record at the default folder, the same turn delivered.

## What Changes

- `symphron install --check` names the records folder it resolved and reads.
- For Hermes, the check states that the hooks run in the Hermes gateway process and that the
  gateway's environment selects the records folder.
- `README.md` gains an Install section that says the same where a person installs, not only where
  they debug.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `install`: the check reports the records folder and, for Hermes, the process that reads it.

## Impact

- `src/symphron/install.py`, `src/symphron/cli.py`, `tests/test_install.py`, `README.md`.
- No change to what `--apply` and `--uninstall` write, and none to where records are kept.
