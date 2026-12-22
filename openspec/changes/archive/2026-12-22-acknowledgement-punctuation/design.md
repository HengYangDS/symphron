## Context

`destinations.decided` folds the text (`"".join(text.split()).casefold()`) and compares it with
`[destinations] acknowledgement_words` when its length is at most `acknowledgement_max_length`.
The measured ledgers show listed words typed with a trailing full stop are not decided.

## Goals / Non-Goals

**Goals:**

- Decide a listed acknowledgement written with punctuation (`继续推进。`, `继续。`, `OK!`).
- Keep earlier rule entries as written: `rule_version` becomes 2.

**Non-Goals:**

- Changing the word list or the length limit.
- Changing any other matching: agreement answers keep their own rule in `state.answer_text`.

## Decisions

- Drop every punctuation character (Unicode general category starting with `P`) together with
  whitespace, before the length check and the membership test, then case-fold. The specification
  names the category, and the guides say punctuation.
- Use the whole punctuation category rather than a trailing set, so the rule has one short
  definition (`punctuation dropped`) that a person can check against any input; on the two real
  ledgers both forms decide the same two distinct texts.
- Bump `rule_version` to 2: the comparison changed, and entries written from now on name the
  version that decided them.

## Risks / Trade-offs

- Dropping inner punctuation could join characters that were not typed as one word; against the
  fixed list of short words the only realistic case is the listed word itself, and a wrong
  decision is corrected by a later agent-written destination.
