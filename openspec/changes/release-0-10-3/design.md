## Context

`VERSION` is the one place the version is written. `main` follows `dev`, and a release creates the
version's tag on the accepted head without moving a branch. A tag once pushed is final.

## Goals / Non-Goals

**Goals:** a tag that holds the five Changes, with notes that say what a person notices after
upgrading.

**Non-Goals:** any change to the package's code or tests.

## Decisions

- **`0.10.3`, a patch version.** One Change corrects how a Codex message is identified, one
  corrects prompt paths and the installer's hook state, one corrects import recovery, one restores
  two behaviours a review found regressed before they shipped, and one documents the installer's
  ownership of its skill folders. No command is removed and no setting changes meaning.
- **Tag at the landing.** ETHOS tags the landed head alone; `0.9.0` was not tagged before the next
  version landed and could not be released afterwards.

## Risks / Trade-offs

- A tag cannot be moved or deleted on GitHub, so a mistake in the release needs a new version.
- The internal restructuring of `deepen-record-core` and `deepen-boundaries` is not named in the
  notes: a reader of the changelog acts on behaviour, not on module layout.
