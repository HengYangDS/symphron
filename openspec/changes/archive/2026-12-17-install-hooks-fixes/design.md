# Design

## Context

`install/` plans, applies, checks and removes what Symphron writes into Claude Code's, Codex's and
Hermes's own configuration: hook entries and one marked reply-form block. `hermes_hooks.py` edits
only the `hooks:` block of Hermes's YAML file. `install_run.py` keeps one backup directory per
applying run. `check.py` and `trust.py` report the state without changing it. `cli.py` prints the
reports.

## Goals / Non-Goals

**Goals:**

- Every defect the 2026-12-17 review found in the install path is fixed at its root, with a
  regression test that fails before the fix.

**Non-Goals:**

- No change to the install specification, the manifest format's fields, the JSON report shapes or
  the agent configuration files' formats.
- The `docs` and toolchain findings of the review belong to other workstreams and stay.

## Decisions

- **The Hermes editor works in items, not lines.** An event's value is a block list of items at
  four spaces; each item is its `- ` line and every following non-blank, non-comment line indented
  deeper. A field is read from the dash line's inline text or from a six-space continuation line;
  the first `command:` field gives the item's command, wherever it sits among the fields. One
  command reader replaces `_owns` and `_value`. Every non-blank, non-comment line in an event area
  must be an item dash at four spaces or a deeper continuation; three-space list items are refused
  rather than rewritten. A comment indented deeper than the dash that trails the item belongs to
  it. Removal drops the whole item.
- **The `hooks:` block and an event area follow YAML's comment rule.** A blank line or a comment at
  any indent does not end the block or the area; only the next line at the top level ends the
  block, and only the next non-comment line at the event indent ends the area. The block's range
  ends at its last indented line, so comments after it stay outside. An insertion point trims
  trailing blank and comment lines, so the new item lands above a comment that introduces the next
  event, and a new event key lands after a comment indented deeper than the event key that trails
  the last item. Quoted event keys are unquoted before matching, as the top-level `hooks` key
  already is.
- **A declared entry includes its type and timeout.** For Claude Code and Codex, an entry held "as
  declared" must carry the declared command under the declared matcher, type `command` and the
  declared timeout; otherwise the event is `stale` and apply replaces the entry with the declared
  one. For Hermes, an item is `present` only when its command is Symphron's and its `timeout` field
  equals the declared timeout; an item with another or no timeout is `stale`, and `with_entries`
  removes Symphron's items at that event and writes the declared one at the first removed item's
  position. `states()` takes the declared timeout, and the plan and check pass the same constant.
- **Uninstall finishes the state it was asked for.** A group that held only Symphron's entry is
  dropped, not kept with an empty hook list. A file the run created and that is already gone is
  `restored`, so the run directory is released. When a drifted file already matches its recorded
  before-hash, the item is `restored` without parsing or rewriting the file. A dangling symbolic
  link was not absent before the run: removing what the run created removes the link's resolved
  target and keeps the link, in rollback and in uninstall.
- **A run directory is never shared.** Its name carries the nanosecond, the process id and a random
  token, so two runs in one second never sort out of order or share a backup, and the directory is
  created with `exist_ok=False` so a clash fails before any write.
- **The check tells its states apart.** `_compared` receives the carrier's block state: an absent
  block is `absent`, a broken or unreadable carrier is `not verified` with a fix naming the file.
  A source that was named but does not exist gets its own fix, different from a source never named
  and from one that exists but cannot be read; the wording names no encoding. The carrier is read
  once, and a block and
  its source are hashed over the same stripped text. The plan's carrier status for an existing file
  without a block is `would write`, matching what apply does.
- **Unread reasons are not status tokens.** Codex's per-event status list is joined with `/`, and
  only statuses before an `unread:` reason are compared with the waiting set; unread reasons sort
  last. A source path that `realpath` rejects turns into `unread: unexpected reply`.
- **An entry is named by its command word only.** The scan stops at the first token that is neither a
  keyword, an option nor a `NAME=value` assignment whose name is an identifier; when that token
  cannot be named, the fallback picks the variable name of the first word or `a command`, never an
  argument.
- **The block owns its spacing.** A non-empty file gets the block after one blank line
  (`text.rstrip("\n") + "\n\n" + block + "\n"`), and removal strips the surrounding carriage
  returns and newlines and ends a non-empty remainder with one newline, leaving no blank lines
  behind.
- **The text output carries what the specification names.** An uninstall item with status `mismatch`
  prints its recorded before-hash and current hash, and `absent` for a before-hash the run did not
  record; a reply-form verdict of `different` prints both
  hashes and `absent` prints the source hash; an unreleased run prints its name and says when its
  manifest is missing.
- **Dead code goes.** The carrier branches for a carrier that is not already in the agent list are
  removed (both carriers are agents); `delivery/__init__.py` stops re-exporting `ConfigFault`, which
  no caller imports from there; `_with_entries` loses its unused initial `_events` call; uninstall's
  report lists the run directories that remain and drops the unused `kept` list; the apply catch-all
  chains its cause.

## Risks / Trade-offs

- Refreshing a stale entry replaces the whole entry, so fields a person added inside Symphron's own
  entry are dropped. That entry belongs to Symphron; its declared shape is the one product writes.
- Refusing three-space Hermes lists changes a file that used to be misread into a file the editor
  reports as refused. That is the module's stated rule: refuse what it cannot account for.
- Uninstall of a drifted reply-form block normalizes the newlines around the removed block; the
  unchanged path still restores the recorded bytes exactly.
