## Context

`VERSION` is the one place the version is written. `main` follows `dev`, and a release creates the
version's tag on the accepted head without moving a branch. GitHub protects `v*` tags against
deletion and update, so a tag once pushed is final.

## Goals / Non-Goals

**Goals:** a tag that holds the fixes, with notes that list what a person would notice since `0.7.0`.

**Non-Goals:** any change to the package's code or tests.

## Decisions

- **`0.7.1`, a patch version.** Every entry corrects a defect. The key `kept` in
  `record render --json` and the sentence in the projection's header are additions that belong to one
  of those corrections, and nothing is removed.
- **Release after landing.** The tag is created on the accepted head by `ethos land --release` and
  published with `ethos publish`.

## Risks / Trade-offs

- A tag cannot be moved or deleted on GitHub, so a mistake in the release needs a new version.
