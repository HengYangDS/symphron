## Why

The ledgers are append-only and chained, so a stored words or question row cannot be removed. A
question or answer stored by mistake, such as one that named the wrong version of a reading, stays
in the ledgers and keeps taking part in the agreement state, in quote evidence and in destinations.
The owner asked for a command that withdraws a stored entry.

## What Changes

- A record keeps a withdrawals ledger, chained like the others. A withdrawal names the ledger it
  applies to (`words` or `questions`) and the record id of the entry, with its time and writer.
- `symphron entry withdraw --record NAME --ledger words|questions --message ID [--agent AGENT
--session ID] [--json]` appends one withdrawal. It refuses a message the ledger does not hold
  and one already withdrawn.
- Every reader of the words and question ledgers ignores a withdrawn entry: the agreement state,
  quote verification, the projection, destination listing and `destination set`.
- The withdrawn rows stay in their ledgers unchanged; re-extracting a withdrawn message adds
  nothing and it stays withdrawn.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: a stored words or question entry can be withdrawn, and every reader ignores it.

## Impact

- No change to the existing ledger format; a record without a withdrawals ledger reads as
  holding no withdrawal.
