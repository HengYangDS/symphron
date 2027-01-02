## Why

A full-repository audit (four read-only slices: record core, record view and CLI, delivery and
extraction, install and the rest) found no crash in normal use beyond two bugs and a set of
smaller defects: a sub-agent user record leaves the offered buttons open and misbinds the
person's answer; a reading is cut at an abbreviation before a capital or digit; a FIFO path
hangs `real()`; a record without a working directory hides scoped items and absolute prompt
paths; Hermes reading positions miss messages after the store is replaced; a replaying cursor
reports zero bytes left when the deadline passes; incremental `seen` state grows without bound
and every turn rewrites all cursors; `latest_readings` accepts a duplicate version; `install`
ignores `HERMES_HOME` and `CODEX_HOME`; the reply form is stripped rather than written
verbatim; an Hermes clarify row with two identical questions stops extraction; and a set of
smaller defects listed in the audit report.

## What Changes

- `record/paths.py`: `real()` opens with `O_NONBLOCK`; `_path_token` finds a matching closer for
  a nested opener.
- `record/view.py`: `_sentence` skips common abbreviations; `no_directory` no longer hides
  applied items or absolute prompt paths; `standing` skips rows that are not words; the
  projection header uses the spec wording; plan files are read once per call.
- `record/items.py`: `latest_readings` refuses a repeated `(entry, version)`.
- `record/state.py`: the field check also accepts an approval marker's version.
- `extraction/claude_code.py`, `extraction/extract_hermes.py`, `extraction/questions.py`,
  `delivery/sources.py`: side-chain user records close the offered buttons; Hermes reading
  positions record the last row's identity; a clarify row's identity includes its position;
  control answers honour `active/compacted`; `seen` state moves to an append-only companion
  file; a replaying cursor reports progress from its recorded progress; Hermes parses each
  session config once; `hermes_chats` reads only the needed rows and columns; unused
  place/count fields are removed.
- `install/`: one home resolver honours `HERMES_HOME` and `CODEX_HOME`; the reply form is
  written verbatim; a created block file is removed only when unchanged; a drift uninstall
  restores the original trailing newlines; `output_style` is set only for Claude Code; path
  literals come from their declarations; `install --check` text prints scope and sessions; the
  guides match.
- `screen/`: one sanitisation rule; `reading/`: the test-only `mode` parameter is removed.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

Source, tests and the two guides under `src/symphron`, `tests` and `docs`, within each file's
500-code-line limit.
