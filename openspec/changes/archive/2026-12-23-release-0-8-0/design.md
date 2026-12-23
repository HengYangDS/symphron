## Context

`VERSION` is the one place the version is written. `main` follows `dev`, and a release creates the
version's tag on the accepted head without moving a branch. A tag once pushed is final.

## Goals / Non-Goals

**Goals:** a tag that holds the new delivery, with notes that say what to do after upgrading.

**Non-Goals:** any change to the package's code or tests.

## Decisions

- **`0.8.0`, a minor version.** When an agent receives the record changes, and with it what a person
  can expect of a later prompt. At `0.x` that is a minor bump.
- **Release after landing.** The tag is created on the accepted head by `ethos land --release` and
  published with `ethos publish`.

## Risks / Trade-offs

- A tag cannot be moved or deleted on GitHub, so a mistake in the release needs a new version.
- Without `symphron install --apply` a cleared Claude Code session receives the projection only if its
  id changes; the notes name the command.
