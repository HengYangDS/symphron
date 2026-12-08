## Why

The record reaches Claude Code and nothing else. Hermes is the other agent the person actually
works in, and its own hook surface is proven on this host: on 2026-11-30 one `pre_llm_call` shell
hook's line reached the model on all eight turns of a session, across six resumes in new processes
and the turn after a compaction (`../handoffs/2026-11-30-symphron-first-lane/hermes-probe.md`).
Hermes also stores the request it sends, so what reached the model can be read back there instead
of inferred.

## What Changes

- A hook entry, `symphron hook hermes`, reads Hermes's shell-hook payload on standard input
  (`hook_event_name`, `session_id`) and prints Hermes's own JSON: `{"context": "..."}` on
  `pre_llm_call`, nothing on `post_llm_call`.
- On `pre_llm_call` it puts the record's projection in front of the model within the same
  character budget Claude Code uses, and logs the delivery.
- On `post_llm_call` it updates the ledgers from the session's own store, stopping at the same time
  limit and continuing at the next turn's end.
- It serves only sessions listed under a record in `config.toml`, only until that record's end
  date, and it never blocks a turn or hides a failure.

## Capabilities

### New Capabilities

None: the Hermes hook is another delivery of the `record`, through the existing `delivery`
capability.

### Modified Capabilities

- `delivery`: a Hermes session receives the projection at each turn and updates the ledgers at the
  end of each turn.

## Impact

`symphron hook hermes` in `cli.py` and the shared delivery code in `hook.py`; the person installs
the hook in `~/.hermes/config.yaml` and approves it once. No change to the record, the projection
or the Claude Code path.
