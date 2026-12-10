## Context

The paradigm this repository is governed by keeps one paragraph, `agents_entry` in its
`paradigm.toml` under `[root]`, that every governed repository's `AGENTS.md` must contain verbatim
in its opening. It states where authority sits for an agent working here: the installed ETHOS
product and its reported guidance, OpenSpec for accepted Change intent, and a passing current
`ethos lane prewrite` before any tracked write. The paradigm's own check compares the paragraph
against the document's opening after normalising whitespace, so the copy may be wrapped but not
reworded, and it must come before the first section.

## Goals / Non-Goals

**Goals**

- The paragraph is present, verbatim, in the opening of `AGENTS.md`.
- Nothing else in the file changes.

**Non-Goals**

- Any product behaviour, test, or configuration.
- Editing the paradigm's text, even where a sentence could read more plainly here.

## Decisions

1. **The paragraph is copied, not adapted.** A local rewrite would diverge from the declared entry
   and make the paradigm's check pass on a different sentence than every other repository carries.
   It is inserted as one unwrapped paragraph, because the file keeps one paragraph per line.
2. **It follows the title's one-line description.** The paradigm asks for the opening, and the
   description is what a reader needs first; both precede the first section.

## Risks / Trade-offs

- **The paragraph duplicates the repository's own rules file.** `AGENTS.md` below it states the
  product rules and the shared home rules already say the same about lanes and OpenSpec. That
  repetition is the paradigm's requirement, not a second authority: the paragraph names where the
  authority is, and the sections below state what this repository adds to it.
