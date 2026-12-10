## Why

ETHOS's repository paradigm requires every governed repository's `AGENTS.md` to open with the
paragraph its own `paradigm.toml` declares under `[root] agents_entry`: an agent entering the
repository reads, in the file's own words, that the installed ETHOS product governs, that OpenSpec
owns the Change intent, and that a tracked write needs a passing current `ethos lane prewrite`.
`AGENTS.md` here opens with a one-line description and goes straight into its sections, so the
entry is absent. On 2026-12-11 the paradigm report still listed this repository's `agents-entry` among the
five of the fifteen governed repositories that lack it, and the gap is being closed in each of
them so that the check can become blocking.

## What Changes

- `AGENTS.md` opens with the paradigm's declared paragraph, verbatim and unwrapped, after its
  one-line description and before the first section. Every other line stays as it is.
- A Change records that the paragraph is copied, not written.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The repository's own specifications describe what the product does; a governed repository's
entry file is the paradigm's, not the product's, so no capability changes.

## Impact

- `AGENTS.md`, first paragraph only.
- No source, test or configuration changes.
