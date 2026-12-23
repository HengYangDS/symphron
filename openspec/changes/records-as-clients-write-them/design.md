## Context

Measured on one host on 2026-12-23: 12 of 12 desktop conversations of Hermes 1.0.8 held their directory
in `sessions.cwd`, and the hook was given the directory of the gateway process for each. The store's row
is written before the first `pre_llm_call` of a conversation runs (`agent/turn_context.py`).

## Goals / Non-Goals

**Goals:** the conversations of the current clients are served and read; what is not known still stops.

**Non-Goals:** reading a Codex log of 0.144, whose user rows state neither an id nor a kind; a wider rule
that would let unknown forms pass.

## Decisions

- **The store states the directory.** A payload's directory is that of the process that runs the hook.
  It counts only when the store cannot be read or holds no row, as for a client older than the column.
  A row without a directory, as a messaging channel's, means that there is none: the gateway's own would
  be a false one.
- **The same record twice is one record.** One Claude Code file of 85,537 lines held 1,640 records twice:
  they differed in fields the client keeps for itself, not in text, source or time. Taking the later one
  as a repeat loses nothing, while stopping kept the whole conversation out. Two texts under one identity
  still stop the read, because then it cannot be told which was said.
- **A refused message is the person's.** Hermes keeps the row of a message that the model's safety filter
  refused, out of the model's context and in the transcript. The person typed it all the same.
- **Kinds are added one by one.** Only those that were seen in a store or a log and whose origin the
  client's source or the wrapper of the text shows.

## Risks / Trade-offs

- A record that names Hermes sessions by id is served as before.
- Should Hermes write the row later than the hook runs, the payload's directory would be used again for
  the first turn, and the line on an uncovered directory would show it.
