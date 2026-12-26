## Context

`VERSION` is the one place the version is written. `main` follows `dev`, and a release creates the
version's tag on the accepted head without moving a branch. A tag once pushed is final.

## Goals / Non-Goals

**Goals:** a tag that holds the two Changes, with notes that say what a person notices after
upgrading.

**Non-Goals:** any change to the package's code or tests.

## Decisions

- **`0.10.6`, a patch version.** Two Changes fix audit defects across the command line, install,
  record, extraction and delivery; no command is removed and no setting changes meaning.
- **Tag at the landing.** ETHOS tags the landed head alone.

## Risks / Trade-offs

- A tag cannot be moved or deleted on GitHub, so a mistake in the release needs a new version.
