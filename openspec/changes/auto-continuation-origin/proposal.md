## Why

Claude Code writes a user-role record with `origin: {"kind": "auto-continuation"}`,
`promptSource: "system"`, `turnOrigin: "auto_continuation"` and `isMeta: true` for a turn it
started itself, after a context compaction. The criteria name no class for that kind, so the
extraction stops the whole session record with `UnknownFormat`; on this host a session's ledger
update failed at 2026-12-24 14:09 with `origin.kind='auto-continuation' is not in the criteria for
claude-code`, the same failure the `unclassified` kind caused before 2026-12-20.

## What Changes

- The Claude Code criteria give `origin.kind` = `auto-continuation` the class `other`: the record
  is left out of the messages and counted under `origin.kind=auto-continuation`, and is never
  recorded as the person's own words, like every other message the criteria do not attribute to
  the person. A kind the criteria still do not name stops the run, as before.
- `checked_versions` stays as it is: a checked version is a claim about the whole file, and this
  change adds one row of evidence.
- Nothing else changes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `extraction`: an origin kind the client writes for a turn it started itself is stated as not the
  person's own words, so a record holding one is read rather than refused.

## Impact

`src/symphron/criteria/claude-code.toml` and `tests/test_extract_claude_code.py`. The criteria are
data; no code changes. A record whose update failed is read from its cursor on the next turn.
