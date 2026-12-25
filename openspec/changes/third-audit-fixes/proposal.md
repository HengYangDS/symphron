## Why

A third audit of 0.10.4 on 2026-12-26 read every source module in five parts and found defects
where the code disagrees with its specification or loses data on edge inputs: a closed stdin or a
closed output pipe escapes a hook or a command as a traceback; an items ledger holding another
kind of entry crashes `item add`; an empty body import leaves the record unusable; a partial
destination mark silences new-message prompts; an unshown assistant record's control offer is
applied to the person's words; the Hermes hook reader writes a second entry beside a flow-mapping
entry; an indented grammar field in a body is folded into the previous field; a NUL byte in a
prompt path fails the whole projection; and so on through the install, record, extraction,
delivery and screen layers.

## What Changes

- Screen and command line: output to a closed pipe ends silently; `symphron hook` exits 0 when its
  stdin is closed or unreadable; `NO_COLOR` set to any value disables colour; the JSON log line
  keeps its own level, logger and message over extra attributes; `record render` and
  `record import` name `record extend` for an expired record; `cli.py` reaches subcommands through
  their packages and the shape test refuses the other import form; the top-level usage names
  `record init`'s flags; `wrap` adds no empty line at width 1; `record status` names the record in
  its import hint.
- Install: the Hermes hook reader refuses a flow-mapping list item it cannot read; uninstall on a
  drifted JSON hooks file writes only when removing Symphron's entries changed it and keeps empty
  lists and objects; removal keeps an empty matcher group; `hooks: null` is refused; apply
  computes its write from the bytes it backs up; a declared entry with extra keys is stale; a
  non-directory install state folder is reported; an absent reply-form block reports both hashes;
  a broken allowlist symlink is reported unreadable; an uninstall removes a folder it created;
  the rollback keeps the original error; shell words before a command name it.
- Record: `append` skips other-kind entries when keying; importing a body with no items creates
  the items ledger; a failed first import removes the backup it made; the destination mark is
  created in one step and an unreadable mark is a fault; destinations are listed oldest first by
  time; the body backup is owner-only; `_deliveries` skips entries without an agent; `item show`
  prints the item when the agreement ledger cannot be read; import cleans its scratch file; an
  empty `--agent` or `--session` is refused; `record status` names Hermes rows behind a deadline
  stop; same-timestamp restatements bind the right one.
- Extraction: control offers in unshown assistant records are ignored; client versions are
  counted on every record kind that carries one; Codex continued reads detect message and
  completed-item id collisions; a non-object origin stops; a Hermes text part without a string
  text is counted as not text; Codex records the turn clue for every kind; a plain-text question
  written again after a read is not logged again; a Hermes control row without responses counts
  nothing; a Hermes user row without a uid stops before its reason; the quadratic pieces are
  indexed; a rewritten form with changed answers stops; an empty content list is not a prompt.
- View and delivery: a prompt path with a NUL byte is skipped; an indented grammar field after
  an open field is read as a field; a held file with a non-string prompt is dropped; a running
  status without a readable start time reads as unreadable.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Each fix brings the code to what the accepted specification already states; the audit found
no sentence that needs a new requirement.

## Impact

Source modules under `src/symphron/` in `screen`, `record`, `extraction`, `install`, `delivery`
and `cli.py`, their tests, and no command, output format for valid inputs, ledger format or
setting changes meaning.
