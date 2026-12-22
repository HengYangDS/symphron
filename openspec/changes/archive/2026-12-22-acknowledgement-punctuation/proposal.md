## Why

The acknowledgement rule matches an own typed message against the conventions' word list by its
text with whitespace removed and letter case folded. On this host's two real records people type
listed words with a trailing full stop (`继续推进。`, `继续。`), which the rule does not decide, so
those messages stay undestined until an agent writes a destination by hand. Measured on the two
ledgers: 471 rule decisions, none later overridden; dropping punctuation before the comparison
would decide 16 more messages (two distinct texts) in `ethos-product` and none in
`supply-chain`, with no false match.

## What Changes

- The acknowledgement rule compares the text with whitespace removed, letter case folded and
  punctuation dropped; the `record` specification and both guides state that form.
- `[destinations] rule_version` moves from 1 to 2, so entries written under the new comparison
  name version 2 and earlier entries keep version 1.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: the acknowledgement rule drops punctuation before comparing the text with the word
  list.

## Impact

`src/symphron/record/destinations.py`, `src/symphron/conventions.toml`, the English and Chinese
guides, the `record` specification and its tests. No new dependency and no version bump.
