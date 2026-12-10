## Why

When a Codex automation runs, the client starts the turn itself and hands the model the saved
task as a user-role message whose only stated content kind is `additional_content.automation_run`.
The criteria for Codex do not list that kind, so the extraction stops on any session that has
had a scheduled run, and the turn-end update records the session as failed. Codex's source names
this context as the untrusted source that supplies the prompt when a turn starts from context
alone, and the turn that carries it is declared with the trigger `automation_heartbeat_scheduled`.
It is the scheduler's prompt, not something the person said in that turn, which is how the
extraction already treats a scheduled prompt in Claude Code.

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
