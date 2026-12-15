## Context

`extraction/context.py` gives the judge the previous agent turn of the message it is asked about.
It opened the Claude Code session record and parsed every line from the first until it met the
message, keeping the last assistant record that showed something. The hook calls it at `Stop`,
inside the update's time budget (`[hook]` in `conventions.toml`), so whatever it spends is taken
from the sidecar. Measured on one long session record of 888 MB on 2026-12-15: 2.4 s for the read
from the start; the turn it served stored "deadline reached" although the model answered in 4.4 s.

## Goals / Non-Goals

**Goals:**

- The read costs what lies between the end of the record and the previous agent turn, not the
  size of the record.
- The context found is the one the read from the start found, for every message the record holds
  once.

**Non-Goals:**

- The ledger update's own read: it already continues from a cursor and reads only new bytes.
- The split of the hook's time between the update and the judge.

## Decisions

- **Read backward in blocks.** The record is read from its end, `BLOCK` (1 MiB) bytes at a time,
  splitting each block on newlines and carrying the first, possibly partial, line into the next
  block back. A line longer than a block is gathered whole before it is parsed. One block holds a
  live turn's message and the agent turn before it in the common case; a turn separated from its
  message by large tool output takes more blocks, still bounded by that distance.
- **The nearest occurrence wins.** Read from the end, the message found is its last occurrence in
  the record; read from the start it was the first. A Claude Code record states each message once,
  so the two agree; if a record ever repeated one, the one nearest the end is the live turn's.
- **One helper for what an assistant record showed.** `_shown` holds the rule (text blocks and
  control questions; records with an unshown flag or a synthetic model show nothing) that the loop
  had inline, so the backward loop states only the order of the search.
- **Standard library only.** A survey of the installed tools, the Skills library and its market
  found no reader for this; PyPI's `file-read-backwards` does it but the repository takes no
  dependency without a stated need, and the reader is twenty lines over `seek` and `read`.

## Risks / Trade-offs

- A message absent from the record is still searched for in the whole record, as before; the hook
  only asks about messages its update has just stored, so this is the error path.
- Equality with the old read is pinned by the unit tests on invented records, one per input the
  old read handled (blank, unreadable and non-object lines, hidden and synthetic turns, both
  control shapes, CRLF endings, an empty record, a character split across blocks, a repeated
  message id, the limit, a last line without a newline), and was checked on the newest real
  messages of the local records outside the repository.

## Review answers

The independent review of the whole change found no defect and four points:

- Equality was pinned for fewer inputs than this document claimed: the missing inputs have tests.
- The repeated message id was decided but not pinned: a test pins the nearest occurrence.
- `except ValueError, RecursionError:` drops the parentheses the old line had. Kept: it is the
  form the repository's formatter writes for Python 3.14 (PEP 758), and the commit hook refuses
  the parenthesized form; `delivery/hook.py` has the same form.
- The line reader gives an empty line first for a file that ends with a newline: its docstring
  says so, and the caller skips blank lines.
