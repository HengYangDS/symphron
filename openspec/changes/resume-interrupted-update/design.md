## Context

`ClaudeCodeSource.update` reads this turn's transcript and the record's other known sessions,
writing each session's cursor only after its words are stored. A session read for the first time
has no cursor file; if the hook process is killed during that read, nothing names the session to
the next update.

## Goals / Non-Goals

Goals: an update killed while reading leaves the session discoverable by the next update of the
same record, which reads it from the start. Non-goals: changing when words are stored, the
cursor's meaning, or Codex and Hermes.

## Decisions

- In `one()`, when a file has no cursor and the read is about to begin (deadline not yet passed),
  write `{"path": str(file)} | Cursor().as_dict()` before `read_claude_code`. The cursor at offset
  0 claims nothing stored; a finished read replaces it as before, and a store stopped at its
  limit leaves it at 0 so the next update re-reads from the start. An expired deadline still
  reads nothing and writes nothing.

## Risks / Trade-offs

A transcript that disappears leaves a placeholder cursor; the next update finds its file missing
and reports it only when it is this turn's transcript, as before.
