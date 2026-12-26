## Why

A fourth audit of 0.10.5 on 2026-12-26 read every source module in five parts and reported 65
findings (21 Must fix, 30 Should fix, 14 Nice to have). Each has a concrete input or state and a
wrong result: a lone surrogate crashes output instead of being refused; a hook exits non-zero
when stdout is closed; an empty `--scope` silently scopes the current directory; a non-text
`source` is accepted; `standing` sorts timestamps as text; two same-message restatements defeat
a typed rejection; a flow mapping on a Hermes continuation line makes apply write a second hook;
`entry_name.program` prints option values from a foreign command; an old cursor does not rebuild
the question-log marks; and so on through the install, record, extraction, delivery and screen
layers.

## What Changes

- Command line and screen: lone surrogates in output are replaced rather than raising; the hook
  guards its output and its import fallback and always exits 0; empty `--body`, `--scope`,
  `--name` values and repeated single-valued flags are refused; `wrap` adds no empty line when
  the text starts with whitespace; the install usage line is written once; the UTC stamp and
  flag parsing have one home; `--json` is stripped only as a switch; tabs count as tab stops in
  `display_width`; invalid UTF-8 argv bytes are refused by `item` commands.
- View and delivery: `standing` orders words by instant; non-text `source`, empty `cwd` and a
  NUL in `cwd` are handled as the spec says; `changes` names only kept items; `parse_body`
  refuses a field it does not recognise instead of dropping it; `_prompt_paths` deduplicates
  tokens; `trouble` omits a missing time; Hermes `cwd` is validated; `turn_ended` catches a
  `ValueError`.
- Record core: a typed rejection checks the latest restatement by time and position; destination
  commands catch `OSError`; an `Applies to` pattern with a NUL byte is refused; malformed rows
  are validated in the key functions and in one reading-row validator; `known` counts only
  listed destination messages; a destination row without `to` or a words row without `sha256`
  is a fault; `item add --reading` reports the right impact; `parse_fields` refuses U+2028 and
  U+2029; `check_row` refuses booleans for integer fields; the unused `held` tuple is built only
  when asked.
- Install: a carrier read error refuses that carrier instead of aborting the run; a flow mapping
  on a Hermes continuation line is refused; `:#` is not a block mapping; `entry_name.program`
  withholds a value that may be an option operand; duplicate Hermes fields are refused and
  unknown keys are stale; uninstall refuses an unknown manifest kind; `Run.wrote` hashes the
  bytes it wrote; an unchanged block drift is not rewritten; a pre-existing empty `hooks` object
  is kept; unreadable skills report unreadable; a record fault makes Hermes chats not checkable;
  the output-style fix names the carrier file; an absent block sets waiting; trust handles a
  temporary-directory failure and reports disabled with untrusted or modified; Hermes removal
  trims blank lines; `plan` and `apply` share the block comparison; `_scalar` refuses trailing
  text; docstrings match the sorted order; one helper finds own spans; anchors in
  `hooks_auto_accept` fail closed.
- Extraction: an old cursor rebuilds both walkers' marks; `_prompt` uses the same prompt
  classification as the words walker; origin and promptSource are validated before left-out
  returns and in the form branch; the whole question read judges a repeated record once; a
  dismissed form without answers counts as a form returned with no answer; `turn_ended` compares
  instants; the question `seen` key drops `sessionId`; Hermes `_said` compares displayed text;
  `hermes_chats` includes typed display kinds; the Codex unpaired goal clue names the trigger.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Each fix brings the code to what the accepted specification already states.

## Impact

Source modules under `src/symphron/` in `cli.py`, `screen`, `record`, `delivery`, `install`,
`extraction`, and their tests; no command, output format for valid inputs, ledger format or
setting changes meaning.
