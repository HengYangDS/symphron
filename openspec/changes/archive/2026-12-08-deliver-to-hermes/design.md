## Context

The 11-30 probe (isolated home, Hermes v0.23.5+2) found that a `pre_llm_call` shell hook runs before
every turn's inference, before a resume and after a compaction, and that its `{"context": ...}` line
reaches the model each time. Hermes's shell-hook contract, read from `agent/shell_hooks.py` on
2026-12-08: stdin JSON carries `hook_event_name`, `session_id`, `cwd` and `extra`; stdout JSON is
parsed per event, `pre_llm_call` taking `{"context": "..."}`; `post_llm_call` also exists and ignores
stdout. Hermes's injected context cap is 10,000 characters by default; over it only the head and tail
are kept. The product form fixes the 4,000-character projection budget for every agent.

## Goals / Non-Goals

**Goals:** put the projection in front of a Hermes session at each turn and keep the ledgers current
from that session's own store at the end of each turn, through one hook entry the person installs and
approves in Hermes's own list; never block a turn; show a failure to the model in place of the
projection.

**Non-Goals:** a Hermes plugin package or a marketplace entry; Hermes's desktop app and its gateways
as separate surfaces; changing the projection, the budget or the Claude Code path; a cache of the
projection.

## Decisions

- **One delivery core, two dialects.** `hook.py` keeps the record lookup, the update and the
  projection; `handle_hermes` maps Hermes's event names onto the same two moments and shapes the
  output as Hermes reads it. A second implementation would drift from the first.
- **Project at `pre_llm_call`, update at `post_llm_call`.** Hermes's pre-inference hook is the only
  point before the request is assembled; its post-answer hook is the only point after the turn's
  messages exist. An answer typed now counts from the end of the turn it starts, as in Claude Code.
- **The update keeps the same time limit.** The person's hook entry declares Hermes's own timeout;
  the update stops at `hook.update_seconds` (40) and the next turn's end continues, so a first
  update over a large store (18.8 s measured on Claude Code) never runs past the hook.
- **A failure becomes context, never a block.** Hermes reads `{"context": ...}`; on a failed
  projection the hook prints a short context naming the failure and the body's path. Exit is always
  0. Hermes's block dialect is never used.
- **The projection's growth in history is accepted.** The probe found the injected line stays in the
  stored history, so a per-turn projection adds its size each turn until compaction. Sending an
  unchanged projection as one line was amendment one of round 9 and was withdrawn because it would
  change the owner's choice of 11-19; changing it again goes back to the committee, not here.

## Risks / Trade-offs

- Hermes rewrites or compacts the history, so the injected line is summarised like anything else →
  after a compaction the projection's next delivery restores it; the probe measured exactly that.
- A session id Hermes reuses across a fork → the hook serves the record the id is listed under;
  a fork with a new id is not listed and receives nothing until the person adds it.
- The person's own `pre_llm_call` entry already exists on this host → the product adds a second
  entry rather than editing it; the probe showed several entries run in order.
