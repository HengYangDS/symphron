## Context

`destinations.applied(ledgers, now, words=None)` in `record/destinations.py` resolved `rows`
before `append(ledgers.destinations, prepare=...)` took the lock. Before `destination-mark-owner`
the equivalent `_own_words(ledgers)` call ran inside `prepare`. `delivery/destination_section.py`
has `_excerpt` defined twice; `Mark`'s class docstring contradicts `awaiting`.

## Goals / Non-Goals

**Goals:** keep the words read inside the destinations lock unless the caller supplied the rows;
remove the dead `_excerpt`; correct the `Mark` docstring; test the `words` input.

**Non-Goals:** no change to the acknowledgement rule, the destination entry shape, or the mark
file.

## Decisions

- **Lock scope:** `applied` moves `rows = list(entries(ledgers.words)) if words is None else
  list(words)` into `prepare`, which `append` calls under the ledger lock.
- **Duplicate and docstring:** delete the second `_excerpt`; reword `Mark` to say an absent mark
  counts every word as older.
- **Test:** a test calls `applied(words=[...])` with a snapshot and checks only those rows are
  considered.

## Risks / Trade-offs

- None known; the lock scope and docstring restore the pre-change behaviour.
