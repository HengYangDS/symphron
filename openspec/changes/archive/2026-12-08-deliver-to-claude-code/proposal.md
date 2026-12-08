## Why

The projection exists but reaches no agent. The agreed form (notes, `product-form-v3.md` 5.5) delivers it through each agent's own hooks; for Claude Code: the prompt hook and the session-start hook after a resume or a compaction, installed as a Claude Code plugin that the person approves. A pilot hook outside this repository does this today for a hand-kept list; it is to be replaced. Storing words was also too slow for a hook: every store scanned every message for secrets again (19.8 s on this host's largest record).

## What Changes

- A hook entry, `symphron hook claude-code`, reads the hook's payload: at the end of each turn it updates the ledgers from the session's own record; on each prompt, and after a resume or a compaction, it puts the projection in front of the model. It never blocks a turn; a failure is shown to the agent in place of the projection.
- Which sessions get which record is configured in the person's symphron folder, with an end date, as the pilot does.
- Every delivery is logged with its size and what was shortened or cut.
- Storing words scans only messages not stored yet (and stored ones that held a secret).
- A Claude Code plugin in `adapters/claude-code/` binds the hooks; installing it is the person's step.

## Capabilities

### New Capabilities

None: the Claude Code hook adds no new capability; it delivers the `record` record through the existing `delivery` capability.

### Modified Capabilities

- `delivery`: the Claude Code hook puts the record in front of the session; the Codex delivery check is unchanged.
- `record`: storing words scans only what is new.

## Impact

New modules `hook.py` and `cli.py`, a `[project.scripts]` entry, and the plugin directory. Nothing is installed by this change.

Out of scope: Codex and Hermes delivery (their adapters follow the same hook entry, and the Codex delivery check then moves to the same configuration), the reply form, the install command.
