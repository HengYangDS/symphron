## Why

Extraction returns what a person said and what an agent asked, but keeps nothing. The agreed record needs both kept: the person's words, verbatim and never rewritten, and a log of every restatement and question the agent showed the person, so that a later answer can be bound to the exact version of the reading it answers. Both must show any change made to them afterwards, because the confirmation state is rebuilt from them.

## What Changes

- Add an append-only ledger: one JSON entry per line, each line naming the hash of the line before it, appended under a file lock. Verifying a ledger finds an edited, removed or foreign line.
- Store extracted words in a words ledger, once per message. A message that comes back with different text stops the write; the words are never rewritten.
- Add a question log for Claude Code: each restatement and each question the agent showed the person is logged with its place, its text and hash, and the entry and version it names through a marker such as `[D-14 v2]`. A question without a marker is logged and counted; a restatement phrase without a marker is reported, never filled in.
- The marker and the restatement phrases are data in `conventions.toml`, not code.

## Capabilities

### New Capabilities

- `record`: the words ledger, the question log and the chain that both keep.

### Modified Capabilities

None.

## Impact

New modules `record.py` and `questions.py`, new data file `conventions.toml`, two fields added to the Claude Code criteria (what a form control's questions are called; which assistant content blocks exist). Standard library only (`fcntl` for the lock, so POSIX).

Out of scope: the readings themselves (the processed layer), the state side file and confirmation (the next change), question logs for Codex and Hermes (their extraction changes), and where the record folder is configured (the install command).
