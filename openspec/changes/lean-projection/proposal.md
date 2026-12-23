## Why

Measured on a real record of 126 items: the projection spends two thirds of its text on what is not an
instruction. Every item takes two lines that repeat its id, level and the same agreement state; notes
say when and where something was said; fixed sentences repeat in every delivery. Within the client's
limit 15 items were left out, and 104 of the 111 shown had lost their reading, 42 of them with words
such as "go on" or "as you suggest" that say nothing alone. A later prompt repeats the same waiting
messages each time, and says that words are not stored when a message merely arrived during a turn.

## What Changes

- **One line for each item, grouped by level:** the person's words, then `→` and the reading. The
  agreement state is written only when it is not the usual one.
- **Words too short to tell what they mean keep their reading;** readings of items whose words do tell
  are given up first.
- Notes on when and where words were said, links to items that are not shown, the body's hash, and the
  time of an update that went well are no longer delivered. The body keeps them.
- `symphron item show` prints one item in full, with the times of its words; the header always names it.
- A waiting message is listed once in a conversation, with the agent and session filled into the
  command.
- A later prompt says that a turn stored nothing only when the session's record shows that a turn ended.
- The message to the person appears only when items were left out.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: how the projection shows an item, what it gives up first, and its header.
- `delivery`: what surrounds the projection, and when a later prompt speaks of the ledgers and of
  waiting messages.

## Impact

`src/symphron/record/` (`view.py`, `changes.py`, `destinations.py`), `src/symphron/delivery/`,
`src/symphron/conventions.toml`, `src/symphron/criteria/claude-code.toml`, their tests, both guides and
cases, and `CHANGELOG.md`. No stored data changes.
