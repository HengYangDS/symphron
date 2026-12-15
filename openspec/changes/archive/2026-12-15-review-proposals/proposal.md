## Why

The judge sidecar stores a proposal for each message the person sends, but nothing happens to it
after that: `symphron proposals` lists the cards and the person has no way to answer one. An
accepted card is never written into the record, a message the judge could not answer in the
hook's few seconds (the model not loaded yet, the deadline reached) stays unanswered, and the
three measures the proposals were adopted on (how many are accepted, how many are changed before
acceptance, how long a card takes) cannot be computed from anything stored.

## What Changes

- `symphron proposals review [--record NAME]` shows the unreviewed cards one at a time in the
  terminal. The person accepts a card with Enter, changes its level with a digit, rewrites its
  reading with `e`, rejects it with `r`, skips it with `s` and stops with `q`. Each verdict is
  appended at once to a new `reviews.jsonl` beside the ledgers, with the level and reading the
  person kept, what the judge proposed, and the seconds the card was on screen.
- Before the cards, the same command judges again every message whose latest answer is an
  abstention for a reason the conventions list as passing (the deadline reached, the model not
  loaded), with the longer time the conventions give a review. The new answer is appended to
  `proposals.jsonl` as a `rejudge` entry; the hook's own entry stays.
- `symphron proposals --stats [--record NAME]` prints the three measures from the reviews ledger:
  accepted and rejected cards, of the accepted the share whose level and whose reading the person
  changed, and the median and mean seconds per card; and the cards and abstentions still waiting.
- `symphron proposals --accepted [--record NAME]` lists the accepted cards whose message no item
  of the body quotes yet, with the level and reading to write. The projection delivered to the
  agent gains one line with their count and this command, so the agent writes them into the body.
- Symphron still never writes the body: a card becomes an item only when the agent writes it.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `delivery`: the person reviews the judge's proposals in the terminal, the judge answers again
  what it could not answer in the hook, the review measures are printed, and accepted cards not
  yet in the body are listed and counted in the projection.

## Impact

- A new `src/symphron/delivery/review.py`; `src/symphron/delivery/judge.py` (one function judges
  a message for both the hook and a review), `src/symphron/delivery/hook.py` (the projection's
  line), `src/symphron/cli.py`, `src/symphron/conventions.toml`, the guides and `CHANGELOG.md`,
  and new tests.
- A new ledger, `reviews.jsonl`, beside the others; `proposals.jsonl` gains `rejudge` entries.
- No configuration change and no new dependency.
