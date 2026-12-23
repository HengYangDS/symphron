## Context

`VERSION` is the one place the version is written. `main` follows `dev`, and a release creates the
version's tag on the accepted head without moving a branch. A tag once pushed is final.

## Goals / Non-Goals

**Goals:** a tag that holds both Changes, with notes that say what an agent now reads and what is stored.

**Non-Goals:** any change to the package's code or tests.

## Decisions

- **`0.9.0`, a minor version.** What an agent receives has another form, and there is a new command. At
  `0.x` that is a minor bump.
- **Release after landing.** The tag is created on the accepted head by `ethos land --release` and
  published with `ethos publish`.

## Risks / Trade-offs

- A tag cannot be moved or deleted on GitHub, so a mistake in the release needs a new version.
- A tool that searches a projection for "Basis" or "To confirm" finds neither; the notes say so.
