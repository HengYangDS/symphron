## Context

The list answers found in real session records all belong to questions marked `multiSelect` and hold
only texts, in client versions 2.1.295 to 2.1.326.

## Goals / Non-Goals

**Goals:** a conversation with a multi-select answer is stored whole.

**Non-Goals:** skipping a record the extraction does not understand. The repository's rule that
unknown structure stops the run stands.

## Decisions

- One reply for one question, joined, not one reply for each label. An answer confirms a reading or
  approves an action only when its whole text is an accepted phrase, so a label such as `Approve`
  chosen together with another one approves nothing. Separate replies would each be matched alone. For the same
  reason several labels chosen about one reading correct it, even when each of them alone would
  confirm or reject it.
- The separator is the one the Hermes extraction uses.

## Risks / Trade-offs

- A label that itself holds `"; "` cannot be told from two labels in the stored text. The session
  record keeps the list.
