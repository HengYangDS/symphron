## Context

Words and question rows are chained ledgers whose rows are never rewritten. Agreement state
(`state.compute`), quote evidence (`view.verify_quotes`, `view.read_record`) and destinations
(`destinations._own_words`, `awaiting`, `set_destination`) read those ledgers directly.

## Goals / Non-Goals

**Goals:** one append-only record of withdrawals; every reader ignores a withdrawn entry; one
command to write it; one owner for the withdrawal set.

**Non-Goals:** undoing a withdrawal; withdrawing readings or items (`item withdraw` already covers
items); editing or deleting a row.

## Decisions

- **A separate `withdrawals.jsonl` ledger.** Writing a withdrawal into the ledger it applies to
  would break that ledger's row rules, and marking a row in place would rewrite it. The new ledger
  uses `record.append`, so it has the same lock, chain and head as the others.
- **A withdrawal names a ledger and a message id, and covers every row of that message in that
  ledger.** A form's answers and questions share the message id and differ by position or index;
  withdrawing the message withdraws them together. The key is (ledger, message_id): a second
  withdrawal of the same pair is refused.
- **One read owns the set.** `record.withdrawn(ledgers)` validates the withdrawals ledger and
  returns the pairs; `Ledgers.withdrawn()` exposes it. Each reader filters rows by the pair.
  `store_words` and `store_questions` do not consult it: a re-extracted message is already present
  under its key and adds nothing, and the withdrawal keeps applying by id.
- **The command is `symphron entry withdraw`.** It follows `symphron item withdraw` for writer
  flags (`--agent` with `--session`, or neither for the person) and output.

## Risks / Trade-offs

- A withdrawal cannot be undone. A mistaken withdrawal is corrected by storing or asking again,
  not by removing the withdrawal.
- Readers read the withdrawals ledger on each computation; its rows are few and the read is
  linear in them like every other ledger read.
