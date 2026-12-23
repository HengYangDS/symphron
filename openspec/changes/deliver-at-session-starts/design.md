## Context

Claude Code and Codex keep a hook's added text in the conversation, and both run `SessionStart` again
after a compaction. Hermes adds the text to one request and does not keep it.

## Goals / Non-Goals

**Goals:** the model holds one current projection, open work and boundaries are in it, and a change
made meanwhile reaches the session at its next prompt.

**Non-Goals:** delivery in several parts, delivery to subagents, and any change to what is stored.

## Decisions

- **What a session holds is kept, not inferred.** For each session and agent a small file beside the
  configuration names the record, and for each item a digest of what the session was told of it: its
  words and reading whole and not as excerpts, whether each quote is verified, whether the reading is
  confirmed, corrected or void, and where the item applies. An item is news when its digest differs or
  it is not held; a restatement alone is no news. Times were tried first: a stamp taken before a lock,
  a change of agreement that no item entry records, a new directory, and a start that delivered
  nothing each left a session without something it should have been told.
- **Every session start clears that file before the configuration is read,** so a start that no record
  serves, or whose projection fails, is made up at the next prompt. The file is written last. Missing,
  unreadable or naming another record, it leads to a projection, never to silence.
- **A held item is followed wherever the session goes.** One that left force, or applies elsewhere now,
  is named; one that changed is told even where it is no longer selected.
- **A path or a directory that is new to the session brings its items once.**
- **A turn that ended without an update is told,** by the time of the session's previous prompt.
- **What does not fit becomes a projection,** which says that it replaces the earlier ones and names
  what left. A bulk change would otherwise need its own rules for shortening and cutting.
- **Only the session's own messages are listed as without a destination on a later prompt.** The agent
  that received a message knows where it belongs. The projection counts the messages of other
  sessions without quoting them: a record can span projects, and what was typed in one is not shown in
  another.
- **`clear` is registered rather than inferred.** Whether a cleared session keeps its id is not
  documented, and with the same id the session would still count as holding a projection.
- **Decisions lose their exemption from cutting.** A decision binds when the matter comes up again and
  usually has a file that carries it; an open task or a boundary may exist nowhere else.
- **Within a level the older item goes first,** as the later of two words prevails.

## Risks / Trade-offs

- An agent may follow the record less closely when it is not repeated. This was accepted with the
  plan; the sign to watch for is an instruction in the record that the person has to repeat.
- If the client drops the text of a delivery, or the person takes the conversation back to a point
  before one in the same session, the session goes without it until its next start. No event tells the
  hook of either.
- Two clients that share one session id share what is kept: a change is told to the first that prompts.
- A start during which the hook could not run, as while the command is being reinstalled, is not seen.
- An item cut from the projection counts as held, since the header counts it: it is told when it
  changes.
- One small file is kept for each served session, as the status files are.
- A session that began under an earlier version receives the projection once more at its next prompt.
