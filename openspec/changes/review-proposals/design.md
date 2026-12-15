## Context

`judge-proposals` stores one answer per person message in `proposals.jsonl` and lists them; it
left out answering a card (its Non-Goals). The first real use on 2026-12-15 showed three gaps: the
person reviewed 48 replayed cards on a page outside Symphron, so nothing they decided was stored
where Symphron can read it; of the first 11 live answers 10 were abstentions because the model was
not loaded or the hook's deadline came first; and the measures (acceptance, changes before
acceptance, seconds per card) had to be computed by hand. The person chose to review in the
terminal, one card at a time.

## Goals / Non-Goals

**Goals:**

- A card is answered in a few keystrokes, and the answer, with what the judge proposed and the
  time the card was on screen, is stored at once.
- A message the hook could not judge in time is judged again when the person sits down to review,
  without the hook's limit.
- The three measures come from the stored reviews by one command.
- An accepted card reaches the body through the agent, which is told how many wait.

**Non-Goals:**

- Writing the body. Symphron reads the body and never edits it; the agent writes the item.
- Reviewing agreement answers (`confirm`, `reject`, `no_change`) or `unrelated` answers: the first
  already act through the restatement rules, the second have no reading to accept.
- A self-recall baseline. Where it would join: a review mode that hides the judge's draft and
  stores the person's own level and reading with a `mode` field in the same ledger.
- A page or another front end. Another front end would write the same `reviews.jsonl`.

## Decisions

- **Line input.** Each answer is one line read from standard input: empty accepts; a digit
  changes the level to the n-th of `[body] levels` and accepts; `e` asks for the new reading on a
  second line (an empty line keeps the old one) and accepts; a digit followed by `e` does both; `r`
  rejects; `s` leaves the card for later; `q`, the end of input, Ctrl-C or a closed terminal stops
  it. A line works the same in
  a terminal and from a pipe, so the tests drive the real command. Raw single-key input would need
  `termios` and a separate path for tests; the gain is one Enter per card.
- **One verdict per message.** `reviews.jsonl` is keyed like the proposals ledger, by agent,
  session, message, time and question. A reviewed message is not shown again; a second, different
  verdict for it is refused by the ledger, so a verdict is final once stored. The identity keeps the
  question as stored: a control that is not a form keeps its question in the words ledger, while
  the words ledger's own key nulls it, so a lookup by that key would miss every button answer.
  A verdict refused because another terminal stored one meanwhile is reported and left as stored.
- **What a card is.** For each message the latest answer counts, a `rejudge` entry over the hook's
  `proposal`. A card is an answer whose kind is one of `[body] levels`. Abstentions that remain
  after judging again are counted as waiting, not shown.
- **Judging again.** An abstention whose reason starts with one of `[judge] retry_reasons` is
  judged again before the cards are shown, with `[judge] review_timeout_seconds`. The message is
  rebuilt from the words ledger; its session record is the one a cursor beside the ledgers names
  for that session, and without one the input has no context. The judge call is the hook's own
  (`judge_message` in `delivery/judge.py`), so the input contract and the agreement check are the
  same. The answer is appended as `kind = "rejudge"`, keyed by the time it was made, so the hook's
  entry is kept and each attempt is visible.
- **Seconds.** From printing the card to reading its last answer line, with `time.monotonic`,
  stored to a tenth of a second. A skipped card stores nothing.
- **Written into the body.** An accepted message counts as written when an item of the body, in
  any state, quotes it: one of the item's `Words` quotes is found verbatim in the message, the rule
  the projection uses to verify quotes, and in no other accepted message, since a quote two
  accepted messages share names neither.
- **The projection's line.** When accepted cards wait, the hook adds one line after the status
  line: how many, and that `symphron proposals --accepted` lists them. The projection's budget
  rules are not touched; the line is outside them, like the status line. A reviews ledger that
  cannot be read is named in that line instead of hiding it, as this module's other failures are.
- **Standard library only.** A survey of the installed tools, the Skills library and its market
  found nothing to adopt; terminal prompt libraries on PyPI (`questionary`, `prompt_toolkit`)
  are excluded by the repository's no-dependency rule, and `input()` covers the line protocol.

## Risks / Trade-offs

- A verdict cannot be changed in Symphron once stored. A mistaken acceptance is corrected where
  it matters, in the body, by the agent.
- Judging again runs the local model for each waiting abstention before the first card; with the
  model loaded this is seconds per message, and the command prints its progress.
