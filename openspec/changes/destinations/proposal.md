## Why

Nothing in the record says where each of the person's own typed messages went. A message becomes
an item only when an agent quotes it by hand, and the rest leave no trace. The judge sidecar and
the terminal review cards were meant to fill that gap: they proposed a reading for a message and
asked the person to accept it, but never wrote the body, and they added an external model call
and two sidecar ledgers that the person still had to reconcile with the body. The approved
product design replaces both with one ledger of destinations: every message the person typed
points at an item, or is recorded as not a request with a reason code. This change adds that
ledger, the acknowledgement rule that decides the obvious messages at the end of a turn, the
command an agent uses for the rest, the projection section that lists what still has no
destination, and the counts in `record status`; and it removes the judge and review path in the
same change, since the two are two sides of one responsibility.

## What Changes

- **Destinations ledger.** Each record keeps `destinations.jsonl` beside its other ledgers. One
  entry names a message by its id and text hash, gives its destination (an item of the body, or
  no destination with a reason code the conventions list), and names what wrote it: a rule with
  its name and version, or an agent with client and session. The latest entry for a message is
  in force; earlier entries stay. Only the person's own typed messages need a destination.
- **Acknowledgement rule.** At the end of a turn, after the words are stored, each client's hook
  applies the acknowledgement rule to own typed messages without a destination: a text whose
  whitespace-stripped, case-folded form is in the conventions' word list, within the length
  limit, gets `none` with reason `acknowledgement`, written by the rule and its version.
- **Commands.** `symphron destination set` validates and appends an agent's destination;
  `symphron destination list` applies the rule and prints, oldest first, the person's own typed
  messages still without a destination. Refusals name the offending message, item or reason code
  and write nothing.
- **Projection.** The projection gains a section listing the person's own typed messages that
  arrived after destinations were enabled and have no destination, capped by the conventions,
  with a line for the older backlog. The section never displaces an item: it is shortened and
  then dropped when the budget leaves no room.
- **Status.** `symphron record status` reports how many own typed messages have a destination,
  how many do not, and how many a rule decided.
- **Removed (breaking).** The judge sidecar, the proposals ledger and commands, the review cards
  and measures, `[judge]` configuration, the judge context reader, their tests, their
  specification requirements and the guide section. Existing `proposals.jsonl` and
  `reviews.jsonl` files stay on disk untouched and are no longer read.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: adds the destinations ledger, the acknowledgement rule, the destination commands,
  the projection's undestined-message section, and destination counts in `record status`.
- `delivery`: each client's turn-end update applies the acknowledgement rule; the judge and
  review requirements are removed.

## Impact

Source: new `src/symphron/record/destinations.py`; changes in `record/view.py`, `record/registry.py`,
`record/config.py`, `record/__init__.py`, `delivery/hook.py`, `delivery/session_state.py`,
`delivery/__init__.py`, `extraction/__init__.py`, `conventions.toml` and `cli.py`; deletion of
`delivery/judge.py`, `delivery/review.py` and `extraction/context.py`. Tests: new destination
and projection tests; deletion of the judge, proposal and review tests; updates to the CLI,
record report, guide and hook tests. Documentation: the guide section and mention of proposals in
the READMEs are removed. Configuration: an existing `[judge]` table is ignored. Data: no ledger
is rewritten; existing proposals and reviews files are left where they are.
