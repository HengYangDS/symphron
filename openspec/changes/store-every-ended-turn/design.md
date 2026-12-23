## Context

Read on 2026-12-23. Claude Code's documentation: `StopFailure` "runs instead of Stop when the turn ends due
to an API error", and `Stop` "does not run if the stoppage occurred due to a user interrupt", for which
`Interrupt` runs (2.1.335 and later). Codex's source: an interrupted turn runs the `Interrupt` hooks and
never reaches the `Stop` hooks. Hermes 1.0's source: `post_llm_call` runs only for a turn with a final
answer that was not interrupted, `on_session_end` at the end of every turn. Each of these payloads names
the session and, for Claude Code and Codex, the transcript.

## Goals / Non-Goals

**Goals:** what the person typed is stored whichever way the turn ended.

**Non-Goals:** a Codex turn that ends in an error, for which Codex runs neither hook; a turn during which
the client is killed or closed. `SessionEnd` runs when a client closes, but at the end of every session and
while the person waits for the client to go. Both are stored when the conversation goes on.

## Decisions

- **The same update, by another event.** Nothing new is read or written; the events are added where the end
  of a turn is already named.
- **Hermes runs both hooks after a turn that ended well, and both update.** The second finds nothing new.
  A rule that skipped it by the times of the last prompt and the last update lost the words of a turn
  whose delivery had failed. `post_llm_call` stays, because an older Hermes may run `on_session_end` only
  when a session closes.
- **An unknown event does no harm** from Claude Code 2.1.101 on, which skips an event name it does not know,
  with a warning, and keeps the rest of the file.
- **An update younger than its time limit is not told as unfinished.** Whoever writes at once after an
  interruption starts the prompt's hook while the update runs.

## Risks / Trade-offs

- `Interrupt` does not run while Claude Code exits or when queued messages interrupt the turn; there the
  next turn stores the words.
