## Why

The delivery hook stores the person's words at the end of each turn, but the agent still decides
by itself what each message means and what to write into the record. Symphron holds a marked
reading and its agreement state; it has no way to propose a reading draft, so the person cannot
see a candidate before the agent records one. A local judge sidecar already turns one message and
its context into a proposal — a level, a reading draft, a confidence, or an abstention — under an
agreed interface (`local-models`, 2026-12-14). The hook is the one place where the fresh words,
the transcript context and the conventions meet, so the proposal is produced there.

## What Changes

- The configuration gains an optional `[judge]` table naming the sidecar command, its argument
  list and the time it may take. Without it the hook behaves as before.
- At a Claude Code `Stop`, after the ledgers are updated, the hook takes the messages stored in
  that update, chooses the person's latest own message of this session, builds the sidecar input
  from the contract (the message, the previous agent turn cut to 4000 characters, no record items,
  `last_restated` when the agent restated a stored version), runs the sidecar as a child process
  within the hook's time budget, and appends its answer to `proposals.jsonl` beside the ledgers.
- The sidecar is never allowed to decide an agreement on its own: the hook replaces any
  `confirm`/`reject`/`no_change` answer with an abstention unless the whole message matched the
  record's own agree list and `last_restated` names a stored version.
- A sidecar that is missing, fails, times out or answers something outside the contract yields an
  abstention entry with the reason. Proposals are never written to the record's ledgers and never
  change the body.
- A new command, `symphron proposals`, prints the proposals kept beside the ledgers as a list a
  person can read: one card per proposal, one line per abstention, and a count of the messages
  the judge did not keep.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `delivery`: the Claude Code hook proposes a reading at the end of a turn when a judge is
  configured, and `symphron proposals` lists what it proposed.

## Impact

- `src/symphron/record/config.py`, a new `src/symphron/delivery/judge.py`, `src/symphron/delivery/hook.py`,
  `src/symphron/cli.py`, `src/symphron/conventions.toml`, docs and `CHANGELOG.md`, and new tests.
- The configuration file gains an optional `[judge]` table; existing configurations need no change.
- No new dependency; the sidecar is an external command named by configuration.
- The sidecar path (`local-models/bench/symphron/symphron_judge.py`) is declared here, not copied:
  symphron holds no judge code of its own.
