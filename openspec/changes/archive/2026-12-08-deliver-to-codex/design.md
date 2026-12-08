## Context

The client's contract, read 2026-12-08 from `learn.chatgpt.com/docs/hooks` (release behaviour) and
from the wire schema strings inside `/opt/homebrew/Caskroom/codex/0.174.0/bin/codex`:

- A command hook receives one JSON object on standard input: `session_id`, `transcript_path`
  (string or null), `cwd`, `hook_event_name`, `model`, `permission_mode`; `SessionStart` adds
  `source`, and `UserPromptSubmit` adds `prompt` and `turn_id`.
- `SessionStart` and `UserPromptSubmit` accept
  `{"hookSpecificOutput": {"hookEventName": ..., "additionalContext": ...}}`; the text becomes
  extra developer context. Plain text on standard output is accepted for those two events and
  ignored for `Stop`.
- `Stop` expects JSON when it exits 0 and treats exit 0 with no output as success. Plain text is
  invalid for `Stop`.
- `SessionStart` with `source: "compact"` runs after compaction, including a compaction in the
  middle of a turn, before the next model request.
- `additionalContext` is capped at about 2,500 tokens by default; a longer value is spilled to a
  file and previewed. The projection's 4,000-character budget stays below that.
- `transcript_path` is the rollout JSONL and the documentation says its format is not a stable
  interface. The repository's Codex extraction reads it and states the client versions it was
  checked against; the newest session on this host (0.174.0, 2026-12-07) read as 3 messages and 0
  unreadable lines.
- Codex records trust against the hook's hash: a changed command or version asks for a new review.

## Goals / Non-Goals

**Goals**

- One delivery core for three agents: the same record lookup, projection, delivery log, update
  limit and failure visibility.
- The projection reaches the model at the start of a resumed or compacted session and on every
  prompt.
- The ledgers are updated from the session's own transcript at the end of each turn.

**Non-Goals**

- No new record format, projection or extraction behaviour.
- No change to the Claude Code or Hermes deliveries.
- No hook installation by the tool: the person adds and trusts the hook.

## Decisions

1. **One core, three dialects.** `handle_codex` reuses `_records`, `_status_line`, the update and
   the projection. Only the payload reading and the printed shape are Codex's: the same
   `hookSpecificOutput` JSON Claude Code uses, which Codex accepts for these events.
2. **Project where Codex turns to the model.** `SessionStart` with `source` `resume` or `compact`
   and every `UserPromptSubmit` (the same points Claude Code delivers at; a fresh `startup` gets
   the first prompt's projection). The other `SessionStart` sources add nothing.
3. **Update on `Stop`, from `transcript_path`.** Codex names the rollout file; the extraction
   already reads it. Hermes needed a separate store reader; Codex does not, because the payload
   carries the path.
4. **Print nothing when the turn ends.** `Stop` rejects plain text and accepts empty output as
   success, and a turn's end has nothing to say to the model. A failed update is recorded beside
   the ledgers and shown by the next projection, as in the other two deliveries.
5. **A failure becomes context, never a block.** The projection's failure prints a context naming
   the failure and the body's path; the entry always exits 0.

## Risks / Trade-offs

- **The transcript is not a stable interface.** An unknown shape stops the update with `failed`,
  which the next projection states; the extraction's criteria own the format's meaning and carry
  the versions they were checked against.
- **Trust per hash.** Every change to the hook's command or the installed version asks the person
  to review it again in `/hooks`; the install notes say so.
- **Spill.** A projection that outgrows the default context cap is spilled to a file and
  previewed; the budget keeps it below the cap.
- **Session ids.** Codex thread ids such as `thr_...` and fork or resume ids must be listed exactly
  as the client states them; an unlisted id gets nothing.
