## Why

Conversations are missing from the record without a sign that a person would see. Hermes 1.0 runs every
conversation in one long-lived process and states that process's directory to a hook, so no
conversation of a scoped record is served: it receives no projection and nothing said in it is stored.
Four forms that clients now write stop the read of a whole conversation: a Claude Code file that holds
its history twice, two Hermes display kinds, a Hermes session source and a Codex content kind.

## What Changes

- The Hermes hook takes the directory of a conversation from the client's session store.
- A Claude Code record that a file states again unchanged is taken once; one that differs still stops
  the read.
- Hermes: notices the client injects are left out, a message its safety filter refused is kept as the
  person's, and the sessions of sub-agents are known and left out as delegated ones.
- Codex: the notice of a sub-agent's end is content that the client injected.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `delivery`: which directory a Hermes conversation has.
- `extraction`: a record stated twice, and a refused message.
- `record`: an agent's record stated twice.

## Impact

- `hook.py`, the extraction package, two criteria files, their tests, both guides and `CHANGELOG.md`.
- What was said in conversations of Hermes 1.0 before the upgrade is read at the end of their next turn.
