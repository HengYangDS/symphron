## Why

Release 0.7.0 removed the judge sidecar, its configuration and its answers. Two sentences still
describe it as if it ran: the docstring of `answer_text` says that the delivery hook's judge matches
agreement through it, and a scenario of the `reading` specification lists a judge sidecar answer
among the JSON texts the product reads.

## What Changes

- The docstring of `answer_text` states only what the function does.
- The scenario "Deeper than the limit, on any supported interpreter" lists the JSON texts the
  product reads today.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `reading`: the scenario no longer names a text the product stopped reading.

## Impact

`src/symphron/record/state.py` (a docstring) and `openspec/specs/reading/spec.md`. No behavior
changes.
