## 1. Withdrawal ledger and command

- [x] 1.1 Write failing tests: the withdrawal row is appended and the words and question ledgers
      keep their bytes; a second withdrawal, a message not in the named ledger and a missing
      `--ledger` are refused; the agreement state ignores a withdrawn question and a withdrawn
      control answer; a withdrawn word is not quote evidence and needs no destination; a
      re-extracted withdrawn word stays withdrawn; the withdrawals ledger is chained.
- [x] 1.2 Implement the withdrawal row and read in `record/rows.py` and `record/record.py`, the
      ledger in `record/ledgers.py`, filtering in `record/state.py`, `record/view.py` and
      `record/destinations.py`, and the command in `record/entry_cli.py` and `cli.py`; done when
      task 1.1's tests pass.

## 2. Guide

- [x] 2.1 Document the command in `docs/en/guide.md` and `docs/zh/guide.md` beside the item
      commands; done when the guide tests pass.
