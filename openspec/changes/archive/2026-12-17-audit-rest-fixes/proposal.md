## Why

The whole-repo audit of 2026-12-17 kept twenty findings. The Changes `secret-exits-stalls` and
`remaining-must-fixes` landed findings 1 to 8 and 10 to 11. This Change answers the rest:

- On Codex and Hermes no reading can be confirmed, although the guide says it can and the Hermes
  delivery requirement names a question log the hook does not read.
- A judge sidecar that reaches its time limit keeps the processes it started running.
- A failed projection is logged as a delivery, against the specs' own wording.
- A refused `record init` has already written the configuration and the adoption note, stopping
  every hook from projecting.
- The words store and the question store accept entries the agreement state computation then
  refuses, so one bad entry blocks every projection of the record.
- The installer raises `TypeError` on a valid settings file whose hook event is `null`, an apply
  does not roll back an exception other than a write error, and an uninstall stops at the first
  item that raises.
- The projection refits its budget in square time as the body grows.
- The old Claude Code plugin under `adapters/claude-code` registers the same hooks beside the
  installer's entries.
- `record extend` accepts `--body` and `proposals review` accepts `--stats` without using them.
- Unused exports and copied code remain in `install`, `record`, `install`'s conventions read and
  `extraction.context`.

## What Changes

- The guides state that a reading can be confirmed only in Claude Code, and the Hermes ledger
  update requirement states the words it extracts and stores.
- The judge sidecar runs in a session of its own; when it reaches its time limit its process group
  is killed and the process reaped, and the abstention still names the deadline.
- A delivery is logged only when the projection succeeded.
- `record init` checks the complete resulting configuration with `records()` before writing any
  file; the duplicate name, session and scope checks written by hand and `overlap()` are removed.
- The words and question stores check every entry with the state computation's own row check
  before appending, and write nothing when it refuses.
- The installer's JSON hook reading refuses an event whose value is not a list of matcher groups
  as a fault of that file; an apply rolls back on any exception; an uninstall reports an error of
  one item and goes on with the others.
- The projection keeps a running total of item line lengths while it shortens and cuts items, and
  a test projects three thousand items well within the hook's timeout.
- The Claude Code plugin under `adapters/claude-code`, and the tests that read it, are removed.
- `record extend` refuses `--body`, and `proposals review` refuses `--stats` and `--accepted`.
- `install/__init__.py` exports only what is used; the words ledger verifies through the one
  chain reader; the installer reads the shared conventions; the context forwarding function is
  removed.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: `record init` checks the whole resulting configuration before writing, and the stores
  refuse an entry the state computation would refuse.
- `delivery`: a sidecar over its deadline has its whole process group stopped, and the Hermes
  update extracts and stores the session's words.
- `install`: a hook event that is not a list is a fault of its file, an apply restores on any
  exception, and an uninstall reports each item's error.

## Impact

- Code: `src/symphron/delivery/judge.py`, `src/symphron/delivery/hook.py`,
  `src/symphron/record/registry.py`, `src/symphron/record/config.py`,
  `src/symphron/record/record.py`, `src/symphron/record/state.py`,
  `src/symphron/record/view.py`, `src/symphron/extraction/questions.py`,
  `src/symphron/extraction/context.py`, `src/symphron/install/install.py`,
  `src/symphron/install/__init__.py`, `src/symphron/cli.py`, `docs/en/guide.md`,
  `docs/zh/guide.md`, `CHANGELOG.md`.
- Removed: `adapters/claude-code/hooks/hooks.json`,
  `adapters/claude-code/.claude-plugin/plugin.json`,
  `adapters/claude-code/.claude-plugin/marketplace.json`.
- Tests: `tests/test_judge_proposals.py`, `tests/test_hook.py`,
  `tests/test_record_declare.py`, `tests/test_record_secrets.py`,
  `tests/test_record_in_force.py`, `tests/test_install.py`, `tests/test_install_safety.py`,
  `tests/test_view.py`, `tests/test_ledger_sessions.py`, and new tests for the stores'
  checks and the CLI refusals.
- Formats: no ledger changes. The delivery log no longer holds a line for a failed projection.
- Out of scope: reading the asking call of Codex or Hermes into the question log (finding 9);
  the four smaller items the delivery and CLI audit left out.
