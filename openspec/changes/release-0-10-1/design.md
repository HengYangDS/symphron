## Context

`VERSION` is the one place the version is written. `main` follows `dev`, and a release creates the version's
tag on the accepted head without moving a branch. A tag once pushed is final.

## Goals / Non-Goals

**Goals:** a tag that holds both Changes, with notes that say what happens after upgrading.

**Non-Goals:** any change to the package's code or tests.

## Decisions

- **`0.10.1`, a patch version.** Both Changes correct faults; no setting and no command is new.
- **Tag at the landing.** ETHOS tags the landed head alone. `0.9.0` was not tagged before the next version
  landed, and could not be released any more.

## Risks / Trade-offs

- A tag cannot be moved or deleted on GitHub, so a mistake in the release needs a new version.
