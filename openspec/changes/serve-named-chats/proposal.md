## Why

A private chat with an agent on a messaging channel has no working directory. A record that serves by
directory therefore never serves it: the agent there does not see the person's instructions, and what the
person types there is in no ledger. On one host two such chats held 49 messages. Naming the sessions does
not help, because session ids narrow a record and change with every `/new`.

## What Changes

- A record may name chats, `chats = ["<source>:<chat id>"]`, and serves them besides what it serves already.
- In such a chat the projection holds only the items that apply everywhere, whatever the message names.
- What Hermes is told of a configuration that cannot be used names neither the file nor the fault, which
  may hold a chat id and the setting, because anyone who writes to the bot reads it.
- `symphron install --check` lists the private Hermes chats with typed messages that no record serves, as
  they are written in the declaration.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: what a record may declare.
- `delivery`: which Hermes conversations a record serves, and what they are shown.
- `install`: what the check reports.

## Impact

- `config.py`, `hook.py`, `extract_hermes.py`, `check.py`, `report.py`, their tests, both guides and
  `CHANGELOG.md`. A configuration without `chats` behaves as before.
