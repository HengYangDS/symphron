# Design

## Context

ETHOS declares one changelog preamble sentence in its repository paradigm and reports
`changelog-preamble` when a governed changelog's opening does not carry it. The check compares the
declared sentence as words. The obligation reports and does not block: the accepted requirement in
`repository-paradigm` keeps a changelog report-only, so rewording one is the repository's own act.
See `proposal.md` for why.

## Goals / Non-Goals

**Goals:**

- The preamble carries the sentence ETHOS declares, so the report names no `changelog-preamble` gap.
- The title and the entries that follow stays, unchanged.
- The file's released entries keep their bytes.

**Non-Goals:**

- Changing the format version the repository follows. The paradigm owns it.
- Changing any entry, source, test or gate.
- Touching any other governed repository's preamble.

## Decisions

### 1. Add the declared sentence where the preamble belongs

The file has the place between the title and `[Unreleased]`, where the file has nothing. The declared sentence goes there, so the opening carries it and a reader
meets it before the first entry.

Alternative considered: rewrite the whole opening into the sentence alone. Rejected: it drops what
this repository's file states about itself, which the requirement keeps.

### 2. Leave released entries as written

`preamble_errors` reads the opening alone. Released entries are history and stay as written.

## Risks / Trade-offs

- A wrong word in the sentence keeps the gap → the paradigm repair names the sentence ETHOS
  declares, so the next edit copies it from there.
- A reader meets a convention sentence the file did not carry before → the sentence states where
  the format and the versions come from, which the file's entries already follow.

## Migration Plan

One commit changes `CHANGELOG.md`. No step reads the version from the preamble at build time, so no
rollback beyond `git revert` is needed.

## Open Questions

None.
