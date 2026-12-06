## Why

A Codex session log has no field on a message that says who sent it: a message the person typed and one another agent queued look the same. What the log does state is how each turn started (a label its client declared) and what kind of thread it is. Those are clues for the person who confirms a message, not evidence of the person.

## What Changes

- Add extraction of a Codex session log into messages, each returned as origin pending, in the order the client handed them to the model, with the declared trigger of its turn and the source of its thread as clues. No Codex message is recorded as the person's own words, and no thread is left out for its source.
- A thread is identified by the first header of its log. A record copied from the thread this one was forked from is left out. Every user-role record that is not returned is counted under its reason.
- A record the criteria cannot place stops the run: an unknown thread source or content kind, a record before the header, a second header that is not the fork parent, a completed item that is not this thread's.
- For all three agents: every user-role record is returned, counted as left out under a reason, or stops the run; no message is returned twice; a session file is read one record per line feed. The rule is tested on seeded mutations of invented records.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `extraction`: adds how a Codex session log is read, and a count by reason of what an extraction leaves out.

## Impact

New criteria file `criteria/codex.toml` and function `extract_codex`; shared reading and recording helpers in the same module; `Extraction.left_out` for all three agents.

Out of scope: replies given through Codex's question control (they are returned as origin pending with the trigger of their turn for now), review-mode messages, the history interface of the app server, and a command that runs over many logs (it has to name a log that stopped and go on with the rest). Not observed yet, and stated as such: a thread the person forked, a terminal thread, a person typing into a sub-agent's thread.
