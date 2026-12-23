## Context

Read on 2026-12-23. Claude Code's documentation: `StopFailure` "runs instead of Stop when the turn ends due
to an API error", and `Stop` "does not run if the stoppage occurred due to a user interrupt", for which
`Interrupt` runs (2.1.335 and later). Codex's source: an interrupted turn runs the `Interrupt` hooks and
never reaches the `Stop` hooks. Hermes 1.0's source: `post_llm_call` runs only for a turn with a final
answer that was not interrupted, `on_session_end` at the end of every turn. Each of these payloads names
the session and, for Claude Code and Codex, the transcript.

## Goals / Non-Goals

**Goals:** what the person typed is stored whichever way the turn ended.

**Non-Goals:** a turn that ends because the client itself is killed or exits, for which no hook runs; a
Codex turn that ends in an error, for which Codex runs neither hook. Both are stored when the
conversation goes on.

## Decisions

- **The same update, by another event.** Nothing new is read or written; the events are added where the end
  of a turn is already named.
- **Hermes runs both hooks after a turn that ended well.** The second finds that an update ran since the
  person's message and does nothing. `post_llm_call` stays, because an older Hermes may run
  `on_session_end` only when a session closes.
- **An unknown event does no harm.** Claude Code skips an event name it does not know, with a warning, and
  keeps the rest of the file.

## Risks / Trade-offs

- `Interrupt` does not run while Claude Code exits or when queued messages interrupt the turn; there the
  next turn stores the words.
