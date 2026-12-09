## Context

- Hermes registers and runs its shell hooks in its gateway process (the launchd job
  `ai.hermes.gateway`), not in the shell that runs `symphron install`, and the gateway's environment
  is not that shell's environment.
- On 2026-12-09 a real Hermes turn showed it: with `SYMPHRON_HOME` set only in the CLI, the hooks
  found no record and the agent answered NONE; with a record at the default folder
  (`~/.config/symphron`), the same turn delivered.
- `install --check` runs in the person's shell and resolves the records folder from `SYMPHRON_HOME`
  or the home default.

## Goals / Non-Goals

- **Goal**: `--check` names the records folder it read, and states for Hermes that the gateway
  process and its environment select that folder, so a person can see a mismatch.
- **Goal**: `README.md` says the same where a person installs.
- **Non-goal**: reading the gateway's actual environment, or changing where records are kept.
- **Non-goal**: any change to what `--apply` and `--uninstall` write.

## Decisions

### The check names the folder it read instead of guessing the gateway's

- **Decision**: `check()` returns `records`, the folder it resolved from `SYMPHRON_HOME` or the
  home default, and the report prints it. A Hermes agent entry carries `hook_host: gateway`, and
  the printed report states that the Hermes gateway's environment selects that folder.
- **Why**: naming the folder the check actually read makes any disagreement visible; naming the
  gateway's would report a folder this process cannot see.
- **Alternative rejected**: asking the gateway process for its environment through
  `launchctl procinfo` or its configuration. That needs another process and privileges, and its
  answer still would not be what the hook process resolved when it ran.

## Risks / Trade-offs

- The check cannot prove the gateway reads the same folder; it can only show which folder it read
  and that the gateway decides. A person can still see a mismatch and fix it where the gateway
  starts.
- One report key and one printed line are added; nothing else reads them.
