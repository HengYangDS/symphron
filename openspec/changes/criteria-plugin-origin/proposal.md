## Why

Claude Code 2.1.345 writes a user-role record for a plugin's slash command with
`origin: {"kind": "plugin", "name": "..."}`. The criteria name no class for `plugin`, so the
extraction refuses the whole session record with `UnknownFormat`, and the two records on this host
whose sessions ran such a command stop updating at that line.

## What Changes

- The Claude Code criteria give `origin.kind` = `plugin` the class `other`: the record's text is
  kept verbatim with its provenance and left out of the person's words, like every other message
  the criteria do not attribute to the person. A kind the criteria still do not name stops the run,
  as before.
- `checked_versions` stays as it is: a checked version is a claim about the whole file, and this
  change adds one row of evidence.
- Nothing else changes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `extraction`: an origin kind the client writes for a plugin's command is stated as not the
  person's own words, so a record holding one is read rather than refused.

## Impact

`src/symphron/criteria/claude-code.toml` and `tests/test_extract_claude_code.py`. The criteria are
data; no code changes. A record whose update failed is read from its cursor on the next turn.
