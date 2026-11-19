## Why

A Codex session log has no field on a message that says who sent it: a message the person typed and one another agent queued look the same. Each turn, however, records the trigger its client declared when it started the turn. That is the only per-message evidence found so far, and it is enough to tell the desktop input box from a queued message and from a scripted run.

## What Changes

- Add extraction of a Codex session log into messages sorted by the evidence of the turn they belong to.
- A message is the person's own words only in an interactive thread, in a turn the input box started. Every other message is returned as origin pending, with the declared trigger and the thread's source as clues. A sub-agent thread is left out whole.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `extraction`: adds how a Codex session log is sorted.

## Impact

New criteria file `criteria/codex.toml` and function `extract_codex`; shared reading and recording helpers in the same module.

Out of scope: replies given through Codex's question control (they are returned by the trigger of their turn for now), review-mode messages, the history interface of the app server, and the terminal client, none of which has been observed yet.
