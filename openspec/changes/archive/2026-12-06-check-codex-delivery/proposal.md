## Why

The product puts the record's view in front of a Codex session through lifecycle hooks. Whether a hook's output reaches the model on every prompt, after a resumed session and after compaction is documented but has not been observed. The design must not rest on it before it is seen.

## What Changes

- Add a Codex plugin whose hook reports, in one line, the lifecycle event that ran, and logs it.
- The hook acts only in directories the person has enabled and never blocks a turn.

## Capabilities

### New Capabilities

- `delivery`: puts the record's view in front of an agent's session at the moments the agent offers.

### Modified Capabilities

None.

## Impact

New directory `adapters/codex/` (plugin manifest, hook definition, hook program) and a local marketplace file for installing from a checkout. Installing it adds a marketplace and a plugin to the person's Codex configuration through Codex's own commands; the hook stays skipped until the person reviews and trusts it in Codex.

Out of scope: the real view, Hermes and Claude Code delivery, and the reply form.
