## Why

The projection tells the agent when the ledgers were last updated, as a UTC stamp
(`Ledgers updated 2026-12-13T18:33:34Z.`), and nothing in it says when the message the agent is
answering arrived. An agent that reports clock times to the person in the person's own time reads
the one time it is given: it writes the UTC stamp as local time, or takes the ledger update for the
message. On one host's records an agent's reports carried seven wrong clock times in one day; four
were UTC written as local time and two were the ledger update taken for the time of a message. A
rule asking agents to convert had held for three weeks without stopping it.

## What Changes

- Each projection carries the time it was made, in the host's local time with its UTC offset. On a
  prompt (Claude Code and Codex `UserPromptSubmit`, Hermes `pre_llm_call`) the line says that this
  is when the turn's message arrived; at a session start it says when the projection was made.
- The ledger status line states the time of the last update, or of the failed or unfinished one, in
  the same form.
- The ledgers, the status files and the delivery log keep their times in UTC, unchanged.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `delivery`: the projection's context opens with the time it was made and states the ledger time
  in the host's local time.

## Impact

- `src/symphron/delivery/hook.py`: one helper turns a stored stamp into local time; `_context` adds
  the line; `_status_line` converts its three times.
- Tests for the three hooks, and a test helper that sets the process's time zone.
- No configuration: the local zone is the one the host's system clock uses.
