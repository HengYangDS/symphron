## Why

The ledgers keep the person's words and what each agent showed them, but nothing yet says whether a reading was confirmed. The agreed format (notes, `record-format.md` section 3) makes the agreement state something the program computes from three inputs and never something an agent writes: the question or restatement actually shown, the version of the reading it named, and the person's answer. Round 8 of the committee added that confirming a reading does not approve a hard-to-undo action it authorizes.

## What Changes

- Add a readings ledger: each version of a reading, with its entry, version number, text and hash, the words it quotes, and whether it authorizes a hard-to-undo action. A new version never changes an old one.
- Add `state`: for each version, its agreement state rebuilt from the words ledger, the question log and the readings ledger alone, with the evidence of each confirmation or correction.
- Control answers confirm or correct the version the question named; typed confirmations count only when they directly follow the restatement of exactly one version and come from the person's own words. Silence, cancellation and answers to an older version change nothing.
- A version that authorizes a hard-to-undo action shows "approval not granted" until an approval of that action is recorded.

## Capabilities

### New Capabilities

None: the agreement state extends the `record` capability, which already exists.

### Modified Capabilities

- `record`: readings and the agreement state.

## Impact

New module `state.py`; readings are appended through the existing ledger. The turn count for "not contradicted" and the approval words are data in `conventions.toml`.

Out of scope: the five-turn rule for readings never shown (it needs the agents' turns, which come with the views), confirming origin-pending words of Codex and Hermes (the next piece), and the views.
