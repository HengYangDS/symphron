## Why

Claude Code puts at most 10,000 characters of a hook's `additionalContext` in front of the model. A
longer text is saved to a file and replaced by its path and a preview of about 2,000 characters. A
record's `budget` may be larger than that, and nothing says so: the delivery log then reports a whole
projection, with nothing shortened or cut, while the agent sees its first few lines.

## What Changes

- The Claude Code criteria state the client's limit and the version it was read in.
- The hook fits the projection into what the limit leaves after the lines around it, whatever
  budget the record declares. A smaller budget stays in force.

Out of scope: delivering a projection in several parts, which would let a larger budget take effect.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `delivery`: the projection a client receives never exceeds what that client puts in front of the
  model, unless the items that are never cut alone do.

## Impact

`src/symphron/criteria/claude-code.toml`, `src/symphron/delivery/hook.py`, `tests/test_hook_limit.py`,
the English and Chinese guides and `CHANGELOG.md`.
