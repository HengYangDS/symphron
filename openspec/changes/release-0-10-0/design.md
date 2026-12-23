## Context

`VERSION` is the one place the version is written. `main` follows `dev`, and a release creates the
version's tag on the accepted head without moving a branch. A tag once pushed is final.

## Goals / Non-Goals

**Goals:** a tag that holds both Changes, with notes that say what to do after upgrading.

**Non-Goals:** any change to the package's code or tests.

## Decisions

- **`0.10.0`, a minor version.** A new setting and new hook entries. At `0.x` that is a minor bump.
- **Release after landing.** The tag is created on the accepted head by `ethos land --release` and
  published with `ethos publish`.

## Risks / Trade-offs

- A tag cannot be moved or deleted on GitHub, so a mistake in the release needs a new version.
- Without `symphron install --apply` the new entries are not written, and turns that fail are stored as
  before; the notes name the command.
