## Why

The 2026-12-17 audit's documentation and toolchain items (plan W5.1–W5.11) were checked one by
one against the current guides, case, README, AGENTS.md and mise configuration. Six items
(W5.1, W5.2, W5.5, W5.6, W5.7, W5.9) describe text that is already correct, and one code hint
(W5.1's `outside()` wording) already matches the guide's claim. Five gaps remain:

- The worked case's snippet that adds a Codex session shows a bare `sessions = [...]` line, with
  no `[[record]]` table around it, so it is not the TOML the configuration parses (W5.4).
- Neither guide states where `config.toml` lives by default (`~/.config/symphron/`, or the
  folder `SYMPHRON_HOME` names); the reader meets `config.toml` before ever learning its path
  (W5.8).
- `AGENTS.md` says code, comments, command output and documents are in English, with no word on
  `docs/zh/`, whose guides and case are deliberately Chinese (W5.3).
- The mise `fix` task regenerates the lockfiles while `[settings] locked = true`; nothing states
  that regeneration, not installation, is what `fix` is for, so the pairing reads as a
  contradiction (W5.10).
- The Chinese guide calls `proposals --stats` "三项指标" (three measures) and then lists four
  groups: accepted and rejected cards, changed level and reading shares, median and mean seconds,
  and waiting cards and abstentions (W5.11).

## What Changes

- The case snippet gains its `[[record]]` table header in both languages.
- Each guide's line on where the ledgers live now names the configuration's folder as
  `~/.config/symphron/` by default and the folder `SYMPHRON_HOME` names otherwise.
- `AGENTS.md`'s English rule names the Chinese docs as the standing exception.
- The mise `fix` task's comment states that `locked = true` binds installation, while `fix`
  regenerates the lockfiles the lock then pins.
- The Chinese guide counts the `--stats` measures as four groups, and the English sentence is
  left as it is (it counts no number).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. No product behaviour changes; documentation and toolchain comments only.

## Impact

`docs/en/guide.md`, `docs/zh/guide.md`, `docs/en/case.md`, `docs/zh/case.md`, `AGENTS.md`,
`.config/mise/config.toml`. No source file, specification, ledger or package metadata changes.
