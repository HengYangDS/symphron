## Context

`VERSION` is the one place the version is written. `main` follows `dev`, and a release creates the
version's tag on the accepted head without moving a branch. A tag once pushed is final.

## Goals / Non-Goals

**Goals:** a tag that holds the three Changes, with notes that say what a person notices after
upgrading.

**Non-Goals:** any change to the package's code or tests.

## Decisions

- **`0.11.0`, a minor version.** A new command, `symphron entry withdraw`, and a new withdrawals
  ledger beside the record's other ledgers. At `0.x` that is a minor bump.
- **Tag at the landing.** ETHOS tags the landed head alone.

## Risks / Trade-offs

- A tag cannot be moved or deleted on GitHub, so a mistake in the release needs a new version.
