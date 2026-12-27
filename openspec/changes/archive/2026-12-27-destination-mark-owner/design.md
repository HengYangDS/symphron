## Context

`destinations.mark` (141-207) and `_after` (209-231) read the same mark file with opposite
policies for a malformed value; `awaiting` (209) and `applied` (233) read the words ledger in
two ways; `section` (344-389) is called by `delivery/context.py`; `command` (391-494) is the
CLI for `symphron destination`.

## Goals / Non-Goals

**Goals:** one mark object with one policy; one words input for `awaiting` and `applied`; the
prompt text and the command owned by the layers that use them.

**Non-Goals:** no change to the mark's JSON shape, to destination entries, to the section's
lines or to the command's output.

## Decisions

- **Mark:** `Mark(ledgers)` reads the mark: an absent file is None and counts every word older;
  a file that cannot be read or has no non-negative `after` raises `DestinationFault` both when
  reading and when marking, instead of resetting a corrupt mark. `write(count)` keeps the
  write-once whole-file create (link, or exclusive create without links).
- **words input:** `awaiting(ledgers, words=...)` and `applied(ledgers, now, words=...)` pass
  the same rows to `_own_words`; `applied` reads them once per call.
- **Layers:** `delivery/destination_section.py` holds `section`; `record/destination_cli.py`
  holds `DESTINATION_USAGE` and `command`, re-exported by `record/__init__.py` under the same
  names so the CLI dispatch is unchanged.

## Risks / Trade-offs

- A mark that exists and cannot be read now fails `mark` instead of being rewritten; this is
  the stated policy `_after` already had.
