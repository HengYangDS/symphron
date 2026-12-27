## Why

The independent review of `destination-mark-owner` found three defects in its result:
`applied` reads the words ledger before taking the destinations lock when no `words` input is
given, where the code before the change read them inside `prepare` under the lock, so a word
appended meanwhile can miss its acknowledgement entry for that call; `delivery/destination_section.py`
defines `_excerpt` twice; and the `Mark` docstring says an absent mark counts no word as older
while `awaiting` counts every word older.

## What Changes

- `applied` reads the words ledger inside `prepare` when `words` is None; a caller-supplied
  `words` stays a snapshot.
- The duplicate `_excerpt` is removed.
- The `Mark` docstring states what the code does, and a test covers `applied(words=...)`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. No behaviour changes beyond the lock scope already promised by the docstring.

## Impact

`src/symphron/record/destinations.py`, `src/symphron/delivery/destination_section.py` and the
destination tests.
