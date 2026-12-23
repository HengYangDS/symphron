## Context

Measured on one host on 2026-12-23: 12 of 12 desktop conversations of Hermes 1.0.8 held their directory
in `sessions.cwd`, and the hook was given the directory of the gateway process for each. The store's row
is written before the first `pre_llm_call` of a conversation runs (`agent/turn_context.py`).

## Goals / Non-Goals

**Goals:** the conversations of the current clients are served and read; what is not known still stops.

**Non-Goals:** reading a Codex log of 0.144, whose user rows state neither an id nor a kind; a wider rule
that would let unknown forms pass; taking a Claude Code record once that one file states twice.

## Decisions

- **The store states the directory.** A payload's directory is that of the process that runs the hook.
  It counts only without a store, a column or a row, as for a client older than the column. A store that
  is there and cannot be read stops the hook with a line instead: the gateway's directory may lie in a
  scope, and its items would reach a foreign conversation. A row without a directory, as a messaging
  channel's or a terminal's after `/new`, means that there is none, and the first turn says so.
- **A refused message is kept.** Hermes keeps the row of a message that the model's safety filter
  refused, out of the model's context and in the transcript. The kind it had is overwritten, so an injected
  notice that was refused cannot be told from a typed message. It is returned as pending, as every
  message of this client is. The evidence does not name the refusal: a row that was stored before it was
  refused would then differ from its stored entry when the store is read again from the start.
- **A sub-agent's session that a chat took over is the chat's.** The client marks it and keeps the mark of
  the delegation as lineage. The task the agent wrote there first is then returned as pending too.
- **A Claude Code history written twice into one file still stops the read.** Two of 33,644 session files on
  one host hold one. Taking the repeats once was built and taken out again: a question and its answer are
  told by their order, a repeat disturbs it, and each version left a case in which a later "Yes" passed
  for the approval of something refused before. Stopping loses nothing without a sign.
- **Kinds are added one by one.** Only those that were seen in a store or a log and whose origin the
  client's source or the wrapper of the text shows.

## Risks / Trade-offs

- A record that names a Hermes session and also declares a scope served it by the gateway's directory
  before, when that lay in the scope. Without a directory in the store it no longer does.
- When Hermes fails to write a new conversation's row, which it logs and tries again at the next turn,
  the payload's directory decides for that turn.
- A conversation that moves to another directory has its earlier words stored in the record that serves it
  then as well.
