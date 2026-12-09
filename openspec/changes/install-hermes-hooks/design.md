## Context

Read on this host on 2026-12-09, on Hermes 1.0.0:

- `~/.hermes/config.yaml` holds a top-level `hooks:` mapping. Each event maps to a block list of
  entries shaped `- command: '…'` on one line and `timeout: 3` on the next. A foreign entry already
  sits under `pre_llm_call`, and a non-list key (`output_spill: {max_chars: …}`) sits beside the
  events, so the writer must treat a mapping-valued key as not-an-event rather than an error.
- The repository is standard-library only, so no YAML parser may be imported; the earlier Change
  named this as the reason Hermes was left out. Surveyed on 2026-12-09 with `tool-survey`: no
  deployed Skill, Skills-market package, native CLI or installed tool covers editing one YAML
  mapping in place, and a general YAML library would be a dependency the standard-library rule
  forbids.
- Hermes runs a hook with the command's standard input carrying `{hook_event_name, session_id}`;
  `pre_llm_call` accepts `{"context": …}` and `post_llm_call`'s output is ignored. The delivery
  command already answers both.

## Goals / Non-Goals

**Goals**

- One command whose plan, apply, uninstall and check treat Hermes's two entries exactly as they
  treat the other agents' entries.
- Every byte of the file outside Symphron's own lines stays as it was, and a structure the editor
  cannot account for stops that file's item instead of being guessed at.
- The existing run record, rollback and hash verification cover the file unchanged.

**Non-Goals**

- A general YAML writer or parser: flow style, anchors, aliases, multi-line scalars and block
  chaining stay out of scope. The editor handles the block mapping and block list that Hermes
  itself writes and refuses the rest.
- Rewriting Hermes's file through Hermes's own Python API: the command does not import another
  product's runtime.
- Touching the reply-form block, the other agents' entries or anything about trust.

## Decisions

1. **A line editor over the `hooks:` block only.** The editor works on the file's lines: it finds
   the top-level `hooks:` key, then the event keys at exactly two spaces of indent inside it, and
   edits only those. A file with a second `hooks:` key, tabs in the block, a body that is not
   two-space mapping keys (a block sequence, a plain scalar, an event key at another indent), an
   event holding a block mapping, or an event whose value is not a block list is refused with
   `InstallFault`, and nothing at that file is written.
2. **Ownership by the exact command.** An entry is Symphron's only when its command is exactly
   `symphron hook hermes`, read through the quoting and any trailing comment; a different command
   in the same list stays.
3. **Insertion points.** An entry is appended to its event's list at the list's own indent; a
   missing event is appended at the end of the `hooks:` block at two spaces; a missing `hooks:` key
   appends a new block at the end of the file. The written lines use the same single-quoted style
   the file already uses for a command with spaces.
4. **Removal mirrors the JSON path.** The common case restores the recorded before-bytes. When the
   file drifted, the editor removes exactly the command line and the `timeout:` line under it, and
   drops an event key only when the run created it and nothing else remains under it, and the
   `hooks:` key only when the run created it and nothing else remains in the block.
5. **Check reports Hermes as another agent.** The unsupported flag goes; the check's per-agent
   `entries` covers `pre_llm_call` and `post_llm_call`.

## Risks / Trade-offs

- **Style drift.** If a later Hermes writes its hooks in flow style or with anchors, the editor
  refuses the file and `--check` reports the entries missing; the person sees a refused line rather
  than a corrupted configuration. The alternative — a full YAML writer — would put a parser the
  product does not otherwise need into the standard-library-only core.
- **Comment placement.** A comment between an event's key and its first item, or on an entry's line,
  is preserved with the entry it belongs to; a comment the editor cannot attribute stops the file.
- **Editing another product's file.** The same risk the JSON writers already carry: the run record
  and the before-bytes are the guarantee, and an uninstall that cannot match the recorded hash
  reports the file and removes only Symphron's lines.
