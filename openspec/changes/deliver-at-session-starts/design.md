## Context

Claude Code and Codex keep a hook's added text in the conversation, and both run `SessionStart` again
after a compaction. Hermes adds the text to one request and does not keep it.

## Goals / Non-Goals

**Goals:** the model holds one current projection, open work and boundaries are in it, and a change
made meanwhile reaches the session at its next prompt.

**Non-Goals:** delivery in several parts, delivery to subagents, and any change to what is stored.

## Decisions

- **The delivery log says what a session has received.** A session without a logged delivery gets the
  projection; otherwise the time of its last one is the point from which changes count. No new state
  is kept, and a log that cannot be read or written leads to a full projection, never to silence.
- **An item counts as changed when its item entry or its reading was written at or after that time.**
  The stamps hold seconds, so a change in the same second is told twice rather than missed.
- **An item that left force is named with its state.** The projection in the conversation still shows
  it, and nothing else would withdraw it.
- **What does not fit becomes a projection.** A bulk change would otherwise need its own rules for
  shortening and cutting.
- **Only the session's own messages are listed as without a destination on a later prompt.** The agent
  that received a message knows where it belongs. The projection counts the messages of other
  sessions without quoting them: a record can span projects, and what was typed in one is not shown in
  another.
- **`clear` is registered rather than inferred.** Whether a cleared session keeps its id is not
  documented, and with the same id the log would say that it holds a projection.
- **Decisions lose their exemption from cutting.** A decision binds when the matter comes up again and
  usually has a file that carries it; an open task or a boundary may exist nowhere else.
- **Within a level the older item goes first,** as the later of two words prevails.

## Risks / Trade-offs

- An agent may follow the record less closely when it is not repeated. This was accepted with the
  plan; the sign to watch for is an instruction in the record that the person has to repeat.
- If the client drops the text of a logged delivery, the session goes without a projection until its
  next start.
- A session that began under an earlier version keeps the projection it last received.
