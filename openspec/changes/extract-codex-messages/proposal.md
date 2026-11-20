## Why

A Codex session log has no field on a message that says who sent it: a message the person typed and one another agent queued look the same. What the log does state is how each turn started (a label its client declared) and what kind of thread it is. Those are clues for the person who confirms a message, not evidence of the person.

## What Changes

- Add extraction of a Codex session log into messages, each returned as origin pending with the declared trigger of its turn and the source of its thread as clues. No Codex message is recorded as the person's own words.
- A thread is identified by the first header of its log. A sub-agent's or an internal session's thread is left out whole; a record copied from the thread this one was forked from is left out.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `extraction`: adds how a Codex session log is read.

## Impact

New criteria file `criteria/codex.toml` and function `extract_codex`; shared reading and recording helpers in the same module.

Out of scope: replies given through Codex's question control (they are returned as origin pending with the trigger of their turn for now), review-mode messages, the history interface of the app server, a thread the person forked, and the terminal client, none of which has been observed yet.
