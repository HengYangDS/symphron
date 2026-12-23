## Why

A private chat with an agent on a messaging channel has no working directory. A record that serves by
directory therefore never serves it: the agent there does not see the person's instructions, and what the
person types there is in no ledger. On one host two such chats held 49 messages. Naming the sessions does
not help, because session ids narrow a record and change with every `/new`.

## What Changes

- A record may name chats, `chats = ["<source>:<chat id>"]`, and serves them besides what it serves already.
- In such a chat the projection holds the items that apply everywhere and those that a path in the message
  meets, never those of a project alone.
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
