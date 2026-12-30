## Why

An eighth audit of fa7ff5a read every source module in five parts and reported 26 findings
(11 Important, 15 Minor), each with a concrete failing input and a smallest fix. They include
redacted-text matching that loses a bound answer when both stores redact different parts of a
question; `record init` leaving a declared record after item validation refuses the body;
closing fences that accept trailing text; projection cutting items before relation pruning;
bold colon labels that do not parse back; UTF-16 unit budgets against character budgets; CSI
sequences from stored text reaching a pipe or terminal; sidechain user records taken as the
person's words; CRLF carriers reported `different` after apply; unreadable carriers reported
absent; and `prune_created` removing a folder outside the install home for a refused item.

## What Changes

- Record core: make redaction marks on both sides wildcards; run item and `--new` staging
  checks before `record init` writes the declaration; report an over-long marker version as
  `StateFault`.
- Record view and items: close a fence only on a fence line with optional indent up to three
  spaces; recompute kept-item lines after each cut in `project`; refuse a bold label that
  does not read back; strip punctuation without destroying trailing `..`; refuse empty field
  labels; let `item show` print on readings `OSError`.
- CLI, screen, reading and delivery: measure the changes budget in characters; sanitize stored
  text before framing and keep only the frame's own SGR sequences; count control characters at
  their displayed width and expand tabs from the value column; check `--json` repeats
  value-aware per command; intersect Codex `SessionStart` sources with declared start
  sources; reconcile the broken-delivery prompt output with the spec.
- Extraction: leave out sidechain user records and ignore them for typed turns; keep an
  injected Codex message as the last unmarked marker; raise on orphan Hermes rows for a
  missing session; validate timestamps of Hermes user rows before leaving them out; take the
  `own` flag from the latest copy's session.
- Install: compare reply-form and output-style content with line endings normalized; treat
  non-`FileNotFoundError` stat failures as unreadable and refuse them; prune only folders
  owned by items under the install home; remove a created Hermes event key whose remaining
  lines are comments; skip shell redirections when naming a foreign hook program.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Every change corrects behavior the existing record, screen, delivery, extraction and
install requirements state, except the one spec/test conflict listed in the design.

## Impact

Source and tests under `src/symphron/{record,delivery,install,extraction,screen,cli}` and
`tests/`, within each file's 500-code-line limit.
