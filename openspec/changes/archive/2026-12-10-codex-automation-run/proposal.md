## Why

When a Codex automation runs, the client starts the turn itself and hands the model the saved
task as a message whose only stated content kind is `additional_content.automation_run`. In a
local log, that message has the user's role, so the criteria for Codex, which do not list the
kind, stop the extraction on any session that has had a scheduled run, and the turn-end update
records the session as failed. Codex's source names `automation_run` as the untrusted source that
supplies the prompt when a turn starts from context alone; in the same log, the turn that carries
it is declared with the trigger `automation_heartbeat_scheduled`. It is the scheduler's prompt,
not something the person said in that turn, and the extraction's contract already leaves a
scheduled prompt out where a record states one, as Claude Code's records do (requirement
"Messages are sorted by evidence of origin", scenario "A generated record").

## What Changes

- The Codex criteria list `additional_content.automation_run` as injected content, so a message
  that states only that kind is left out and counted, and the rest of the session is read.
- No other kind is added, and an unknown kind still stops the run.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `extraction`: the prompt of a scheduled Codex run is named as injected content.

## Impact

- `src/symphron/criteria/codex.toml`: one more entry in `injected_kinds`.
- `tests/test_extract_codex.py`: an invented scheduled run whose prompt is left out while the
  person's message in the same session is read.
- No code path changes; the existing rule for injected kinds applies.
