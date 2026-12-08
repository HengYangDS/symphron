## Why

The record reaches Claude Code and Hermes. Codex is the third agent the person works in, and its
hook surface is live on this host: `[features] hooks = true`, hooks declared in
`~/.codex/hooks.json`, and the events read from the client's documentation on 2026-12-08
(`learn.chatgpt.com/docs/hooks`, release behavior) and from the wire schema inside the installed
`0.174.0` binary. A command hook receives one JSON object on standard input carrying
`session_id`, `transcript_path`, `cwd`, `hook_event_name` and `model`; `SessionStart` adds
`source` (`startup`, `resume`, `clear`, `compact`, `fork`) and `UserPromptSubmit` adds `prompt`.
`SessionStart` and `UserPromptSubmit` accept `hookSpecificOutput.additionalContext`, which Codex
puts in front of the model; `Stop` expects JSON and treats empty output as success. The
`transcript_path` names the rollout log the repository's Codex extraction already reads: the newest
session on this host (0.174.0, 2026-12-07) gave 3 messages and 0 unreadable lines.

## What Changes

- A hook entry, `symphron hook codex`, reads Codex's hook payload on standard input and prints
  Codex's own JSON.
- On `SessionStart` with `source` `resume` or `compact`, and on every `UserPromptSubmit`, it puts
  the record's projection in front of the model within the same character budget Claude Code uses,
  and logs the delivery.
- On `Stop` it updates the ledgers from the session's own transcript, stopping at the same time
  limit and continuing at the next turn's end; it prints nothing, which Codex treats as success.
- It serves only sessions listed under a record in `config.toml`, only until that record's end
  date, and it never blocks a turn or hides a failure.

## Capabilities

### New Capabilities

None: the Codex hook is another delivery of the `record`, through the existing `delivery`
capability.

### Modified Capabilities

- `delivery`: a Codex session receives the projection at the start of a resumed or compacted
  session and at each prompt, and updates the ledgers at the end of each turn.

## Impact

`symphron hook codex` in `cli.py` and the shared delivery code in `hook.py`; the person adds the
hook to `~/.codex/hooks.json` and trusts it once through `/hooks`, which Codex records against the
hook's hash. No change to the record, the projection, the extraction or the other two deliveries.
