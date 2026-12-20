## Context

The approved product design (§6.6, §6.9, §6.10) makes the projection send only the items that
apply to this round: items that apply everywhere, items whose applicability covers the session's
current directory, and items whose applicability meets a path named in the prompt text. Selection
depends only on those three inputs and calls no model. Items not selected are named by count in
the header; the existing budget rules then run over the selected items. This change adds the
applicability to an item, the commands that write it, the selection in `project()`, and the hook
inputs it reads.

## Goals / Non-Goals

- Goals: an item version carries where it applies; item commands validate and write it; the body
  shows it; the projection selects deterministically by it and names the count not selected.
- Non-Goals: glob or regular-expression patterns; selecting by anything other than applicability,
  session directory and prompt text; backfilling applicability on existing records (a migration
  step after landing); changing the budget, shortening or cut rules.

## Decisions

### Applicability is a top-level field of the item version

An item entry in `items.jsonl` may carry `applies`: a non-empty list of non-empty path pattern
strings. Absent means everywhere. `items.checked` validates it on read and on write; the item
commands are the only writers. The generated body renders it as `- Applies to: p1, p2` using the
`applies_label` of `[body]` in `conventions.toml`, so the person sees it beside the item's other
fields and the hand-edit check compares it like any other field. `adopt` (body import) reads that
label back into `applies`, and `parse_fields` refuses the label so `--field` cannot bypass the
check. A pattern is refused when it is empty, holds a comma (the body joins patterns with `, `),
holds a line break, or starts with `~` (a home is not a property of the record). Patterns are
normalized when written: `.` and `..` resolved and a trailing slash dropped.

Alternatives: storing the list as a generic body field (rejected: the body text would become the
source of a typed value, and `--field` would accept any text); a separate applicability ledger
(rejected: applicability changes with the item and must be versioned with it).

### One anchor and one normalization

A relative pattern resolves against the record's repository root: the nearest ancestor of the body
that holds `.git`, else the body's directory. That is the anchor the Plan check already uses; the
helper is extracted from `body_defects` and shared. A relative path in the prompt resolves against
the session's current directory. Every directory, pattern and prompt path is compared through
`config.real`, which resolves symbolic links and the disk's letter case, so two spellings of one
place compare and contain alike.

### What a pattern matches

A pattern covers a path when they are equal or the path lies under the pattern's directory. An
item is selected when:

- it has no `applies` (everywhere); or
- a pattern covers the session's directory; or
- a pattern meets a path named in the prompt: the pattern covers the path, or the path covers the
  pattern (a prompt naming a directory selects the items that apply to a file under it).

Paths named in the prompt are the whitespace- and punctuation-delimited tokens that hold `/` and
no `://`, with surrounding punctuation dropped; a token without `/`, or one resolving to the
filesystem root, is not taken as a path. Relative tokens need the session's directory and are
skipped without it.

Alternatives: glob patterns (rejected: `fnmatch` is not path-aware and a second pattern language is
not needed for directory and file entries); selecting in the hook (rejected: `project()` owns the
selection so tests and all three hooks share it and the header counts stay in one place).

### Selection before the budget; the header names what was left out

`project()` takes the session's directory and the prompt text (each optional) and filters the
items in force to the selected set before shortening and cutting. `Projection` carries
`not_selected`. When it is above zero, the second line of the projection is
`Not selected for this directory or prompt: N items; see all with: symphron item list --record NAME.`
and the frame measurement includes that line; the budget then applies to the selected items only.
When both inputs are absent every item is selected, so a caller that knows no directory or prompt
keeps today's projection. The destination section keeps its place: it is inserted before
`## Basis`.

### The hooks pass the directory and the prompt

`_context` and `_deliver` take `cwd` and `prompt` and hand them to `project()`. Claude Code and
Codex pass the payload's `cwd` and, on `UserPromptSubmit`, its `prompt`; a `SessionStart` has no
prompt. Hermes passes the payload's `cwd` and `extra.user_message` of `pre_llm_call` (the shape
the installed Hermes serializes its shell-hook payload in).

### `item list`

`symphron item list --record NAME` prints one line per item in ledger order: its id, level, state
and applicability (`everywhere` or the patterns joined by `, `). It is the command the
not-selected header line names.

## Risks / Trade-offs

- Patterns are literal paths, not globs; a user who wants every Markdown file under a directory
  names the directory.
- A relative pattern is anchored at the record's repository root, which may differ from the
  session's directory; a record whose body lives in another repository should use absolute
  patterns.
- Hermes states the firing process's directory in `cwd`; in a gateway that is the gateway's
  directory, so Hermes selection is chiefly by prompt paths and everywhere items.
- Existing items stay everywhere until a migration step fills their applicability; until then the
  projection selects nothing out.

## Migration Plan

No ledger rewrite: an item entry without `applies` applies everywhere. After landing, each record's
items in force get their applicability written with `item change --applies`, from the evidence the
design names (Plan path, Carrier, the message the words came from), asking the person only where
the evidence does not settle it. The body label `Applies to` is now reserved: an existing item
whose custom field used that label is refused on load and should be renamed with `item change`
before upgrading.

## Open Questions

None.
