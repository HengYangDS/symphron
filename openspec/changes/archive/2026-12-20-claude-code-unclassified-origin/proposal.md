## Why

Claude Code 2.1.353 writes a user-role record for a message the host injected, with
`origin: {"kind": "unclassified"}`. The criteria name no class for `unclassified`, so the
extraction refuses the whole session record with `UnknownFormat`, and the `ethos-product` record on
this host stopped updating at that line.

## What Changes

- The Claude Code criteria give `origin.kind` = `unclassified` the class `other`: the record is
  left out of the messages and counted under `origin.kind=unclassified`, and is never recorded as
  the person's own words, like every other message the criteria do not attribute to the person. A
  kind the criteria still do not name stops the run, as before.
- `checked_versions` stays as it is: a checked version is a claim about the whole file, and this
  change adds one row of evidence.
- Nothing else changes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `extraction`: an origin kind the client writes for a host-injected message is stated as not the
  person's own words, so a record holding one is read rather than refused.

## Impact

`src/symphron/criteria/claude-code.toml` and `tests/test_extract_claude_code.py`. The criteria are
data; no code changes. A record whose update failed is read from its cursor on the next turn.
