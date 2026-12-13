## Why

A record narrowed by `conversations` is served to every Claude Code process that carries the
conversation id, and the desktop app's variable for that id is inherited by every process below the
client it starts. A Claude Code client started by a hook of that conversation, such as a plugin that
asks a separate `claude --print` whether the turn should continue, therefore receives the record's
whole projection on its prompt. On this host's supply-chain record, 34 of 97 deliveries between
2026-12-11 and 2026-12-13 went to such clients, 306,149 characters in all. Read on 2026-12-13, the
record's ledgers and cursors held nothing from them; by the code, a child's end of turn could also
have read its session record into the ledgers, which this Change prevents too.

## What Changes

- The Claude Code hook names a session by its conversation id only when the client process that runs
  the hook was not itself started by a Claude Code process. The client states that it was through a
  variable it sets only in the processes it starts, read from the client process's own environment
  as the kernel gives it.
- When that environment cannot be read, as on every system but macOS, the conversation id names the
  session as before.
- The criteria for Claude Code name the variable that carries the client's process id and the
  variable that marks a process the client started.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `delivery`: the conversation id names a session only in a client process the host started.

## Impact

`src/symphron/extraction/incremental.py` and `src/symphron/criteria/claude-code.toml` gain the check;
`src/symphron/delivery/hook.py` applies it when a record in force lists the conversation and not the
session's own id. Records narrowed by `sessions` or by `scope` are unchanged. The check reads one
process's environment from the kernel, once per such hook call.
