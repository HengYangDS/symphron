## Why

`symphron install --check` reports an entry as present when its line is in the agent's file, but
two agents run an entry only after the person has consented to it. Codex runs a user hook only
once its trust is persisted, and that trust is bound to the entry's content and its place in the
file, so an install that shifts the groups leaves the entries untrusted. Hermes runs a shell hook
only when its event and command are in the consent allowlist. On this host, on 2026-12-09, all
five entries were present and none would run, and the check said nothing about it.

## What Changes

- For each Codex entry that is present, the check reports Codex's own trust status for it, read
  through Codex's app-server `hooks/list` within a deadline.
- For each Hermes entry that is present, the check reports whether Hermes has approved it, read
  from Hermes's allowlist and its `hooks_auto_accept` setting.
- A state that cannot be read is reported as unread with the reason; it does not stop the rest of
  the check.
- When an entry waits on the person, the check names the step they take in that agent. It grants
  no trust and no approval itself.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `install`: the check also reports whether Codex and Hermes will run Symphron's entries.

## Impact

- `src/symphron/trust.py`: new module that asks Codex and reads Hermes's consent.
- `src/symphron/hermes_hooks.py`: reads the top-level `hooks_auto_accept` value.
- `src/symphron/install.py`: the check adds each agent's trust states and the step to take.
- `src/symphron/cli.py`: the check's text output shows the states and the steps.
- `tests/test_install_trust.py`: invented allowlists and configuration files, and a fake `codex`
  executable that answers, refuses, stalls or exits.
- No agent's file, allowlist or trust store is written.
