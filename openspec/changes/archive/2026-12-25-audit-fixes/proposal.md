## Why

An audit of `dev` on 2026-12-25 found two places where the product reports one thing and does
another. Both were reproduced by running the shipped code.

- A prompt path that carries a line number selects nothing. `_prompt_paths` drops punctuation
  around a token but keeps `src/app.py:42` whole, so an item that states `applies` as
  `src/app.py` is not shown when the prompt names `src/app.py:42`.
- An event that holds both an old Symphron entry and the current one is reported `present`, so an
  apply leaves both and the client runs the hook twice.

## What Changes

- A path named in the prompt loses a trailing line and column number before it is resolved.
- The JSON and YAML hook-state readers report an event `present` only when it holds exactly one
  Symphron entry and that entry is the declared one; any other number of Symphron entries is
  `stale`, which an apply already replaces with one declared entry.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: a path named in the prompt is read without its line and column number.
- `install`: an event is present only when it holds exactly one Symphron entry, the declared one.

## Impact

`src/symphron/record/view.py`, `src/symphron/install/inspect.py`,
`src/symphron/install/hermes_hooks.py` and their tests. No command, output text, file name or
ledger format changes. An apply now rewrites an event that holds a second Symphron entry; before
this change it left that event alone.
