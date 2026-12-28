## Why

A sixth audit of 7b8470f read every source module in five parts and reported 67 findings (19
Must, 23 Should, 25 Nice; 64 after removing cross-report duplicates). Each has a concrete input
or state and a wrong result: typed answers lost when a relayed word sits in the turn; a typed
rejection discarded beside a prose question; a kindless reading counted by one reader and
skipped by another; a pattern holding `\u2028` changing on re-read; a destination mark written
before a failed append; a crashed `record status` on faulty destination rows; an empty mark left
by a crash in the no-hardlink fallback; an item revived by `item state`; `item show` printing
nothing on a broken readings ledger; a `\u2028` label accepted that does not read back; a
Hermes place forgetting its returned uids; a prose approval marker dropped; relations lost on
the `changes` path; a `check` that stays ok with missing hooks; an uninstall trusting manifest
paths; and so on through extraction, delivery, install, the record and the view.

## What Changes

- Record core: turn boundaries from the person's own and control words only; a typed rejection
  evaluated apart from the question guard and against the latest restatement; one shared
  reading-row predicate; `splitlines` separators refused in patterns; `set_destination` writes
  the mark after the append; `DestinationFault`/`StateFault` caught in `_destination_counts`
  and `destination_cli`; `Mark.write` without a create-empty window; duplicate checks and
  unreachable guards removed; `with_entries` and `verify` dropped as test-only; `_store`
  validates aliases with empty entries.
- Record view and items: one colon rule in `label_reads_back` and `parse_body`; adopted labels
  validated; `set_state` refuses withdrawn and replaced items; `item show` survives a broken
  readings ledger; `record init` catches `OSError` and stores resolved body paths; overlapping
  redaction spans merged; field continuation stops at Markdown block starts; the cut hint only
  when something is shown; roll-forward failures reported; dead aliases dropped; `as_json` from
  parsed flags.
- CLI, screen, reading and delivery: `shown` refreshed from changed items; Hermes rows and
  messages counted apart; the prompt time kept through non-prompt deliveries; one waiting-list
  budget; "questions" counted per question; untested failure branches covered; unused logging,
  `_now`, `mode` and shadowed names removed.
- Install: missing hook entries and chat faults make `check` wait; a refused skill folder does
  not roll back the apply; reply-form markers validated in `check`; tab comments split in bare
  YAML scalars; manifest paths confined to the expected roots; block removal keeps line
  endings; fewer manifest assumptions; focused tests for each.
- Extraction: a Hermes old place without `said` keeps its prior; prose approval markers kept;
  incremental branch copies counted; control display kinds validated; `hermes_chats` shares
  the extraction predicate; an offer needs `ask`; malformed wrappers refused; tail and replay
  edges corrected.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Every change corrects behavior the existing record, delivery, install and extraction
requirements already state.

## Impact

Source and tests under `src/symphron/{record,delivery,install,extraction,screen,reading}` and
`tests/`, within each file's 500-code-line limit.
