## Why

A ninth audit of c1d9914 read every source module in five parts and reported 19 findings
(1 Critical, 6 Important, 12 Minor) plus two duplicated-rule notes, each with a concrete input
and a wrong result. The Critical one: an item heading written without a space after the hashes
(`###D-1 ...`) is silently dropped or merged into the previous item's text. Important ones
include: a typed rejection after one record restates two versions is skipped; the `adopt`
original-body backup is not fsynced; `--json` placed before a value flag corrupts `install`
arguments; switching directories re-delivers an unchanged item as changed; uninstall follows a
symlink introduced after apply and deletes or overwrites a file outside home; a valid JSON hooks
file with an escaped lone surrogate aborts the whole apply.

## What Changes

- Record core: handle typed rejections for every restated version; fsync the adopt backup;
  restrict changed lines' relation names to the current shown ids; recognise quoted TOML keys
  and tables in the config scanners; drop the dead `key is None` branch.
- Record view: match item-depth headings whether or not whitespace follows the hashes; split
  English sentences only when a sentence starter follows; strip trailing ellipses from prompt
  paths while keeping parent-directory tokens.
- CLI and delivery: keep `--json` before subcommands only where a subcommand exists; compute
  the changed mark from items in force and render changed lines against the current directory's
  shown ids, while keeping held ids in force across directories.
- Extraction: judge records before early leaving paths; tell unasked-question answers from a
  form with no answer; sort unknown block types safely; remove the unreachable Codex
  completed-id check; remove the two duplicated rule copies.
- Install: refuse to follow a symlink introduced after apply; fall back to ASCII escaping for
  text that cannot be encoded; hash the absent-block source after CRLF folding; accept Hermes
  block lists indented at the event key's column.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

Source and tests under `src/symphron/{record,delivery,extraction,install,cli}` and `tests/`,
within each file's 500-code-line limit.
