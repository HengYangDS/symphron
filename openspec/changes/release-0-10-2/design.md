## Context

`VERSION` is the one place the version is written. `main` follows `dev`, and a release creates the
version's tag on the accepted head without moving a branch. A tag once pushed is final.

## Goals / Non-Goals

**Goals:** a tag that holds both changes, with notes that say what happens after upgrading.

**Non-Goals:** any change to the package's code or tests.

## Decisions

- **`0.10.2`, a patch version.** One Change adds skills the install command now ships; the other
  corrects a fault in reading a record. No command is removed and no setting changes meaning.
- **Tag at the landing.** ETHOS tags the landed head alone; `0.9.0` was not tagged before the next
  version landed and could not be released afterwards.

## Risks / Trade-offs

- A tag cannot be moved or deleted on GitHub, so a mistake in the release needs a new version.
- The record of a session whose update stopped on `auto-continuation` is read from its cursor after
  the upgrade, so nothing is lost by the delay.
