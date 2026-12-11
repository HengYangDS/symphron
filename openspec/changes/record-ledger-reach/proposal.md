## Why

Adopting the two bodies kept on the machine this product was built on showed that a record cannot
yet replace the older projector there. Three gaps were measured on 2026-12-11. At the end of each turn the
Claude Code hook reads the whole session record twice, once for words and once more for the
question log, which reads it twice again; on records of 570 and 704 MB that took 28 to 53 seconds, while the
installer gives the hook 15, so the update is killed every turn and the ledgers never fill. Only the
session that ends a turn is read, so the words of the earlier sessions a conversation ran under are
never stored, and 108 of the 140 items one body projects stayed unverified. A record narrowed by
session ids stops serving, silently, when the desktop app continues the conversation under a new
session id, which it does after a compaction stop.

## What Changes

- The end-of-turn update reads a session record from where the previous update stopped, in one pass
  that yields the words and the question log together, and keeps its place and the reader's open
  state beside the ledgers. A pass stops at its share of the time limit; what it did not reach is
  the next turn's. A record that was rewritten or replaced is read again from its start.
- The update also reads the records of the other sessions the record serves: the sessions it names
  and those it has served before, each from its own place, after the current session's.
- A session is named by a record when the record's `sessions` list its id, or when the record's
  new `conversations` list the conversation id its client states. For Claude Code the desktop app
  states the conversation id in the hook's environment, and it stays the same when the conversation
  continues under a new session id.
- The time limits come from one declared value: the installer, the plugin and the update read the
  hook timeout from the conventions, and the update keeps a declared allowance inside it.
- `symphron record init` takes `--session` and `--conversation` (each repeatable) and `--budget`,
  and requires a scope, a session or a conversation rather than a scope, so a record narrowed to one
  conversation is declared by the product.
- The projection's status line says how much of the sessions' records is still to be read.
- `CHANGELOG.md` records the change under `Unreleased`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `delivery`: the Claude Code update reads what is new and reaches every session the record
  serves; a session is named by its session id or its conversation id; the update's limit sits
  inside the hook's timeout.
- `record`: `record init` declares session ids, conversation ids and a budget, and needs a scope, a
  session or a conversation.
- `extraction`: buttons whose call was refused before it ran offer nothing, and a refusal an MCP
  server reports is recognised as one. Reading the records of the machine this was measured on
  found both: a refused call's options were still taken as offered, and one whose options were not
  objects stopped the read of an earlier session.

## Impact

- `src/symphron/extraction/`, `src/symphron/delivery/`, `src/symphron/record/`,
  `src/symphron/install/`, `src/symphron/cli.py`, `src/symphron/conventions.toml`,
  `src/symphron/criteria/claude-code.toml` and `adapters/claude-code/hooks/hooks.json`.
- A configuration written before this Change keeps its meaning. Ledgers written before it stay valid;
  the first update after it reads each session record once from its start, and storing adds nothing
  twice.
- Codex and Hermes keep reading their whole session record at each update; a cursor joins them the
  same way when one of their records grows large enough to need it. Forked sessions are not followed:
  a fork is a different conversation unless the person names it.
- Migrating the machine this was measured on stays a host act after the Change lands.
