## Context

`VERSION` is the one place the version is written. `main` follows `dev`, and a release creates the
version's tag on the accepted head without moving a branch. A tag once pushed is final.

## Goals / Non-Goals

**Goals:** a tag that holds the two Changes, with notes that say what a person notices after
upgrading.

**Non-Goals:** any change to the package's code or tests.

## Decisions

- **`0.10.5`, a patch version.** One Change fixes the third audit's defects across the command
  line, install, record, extraction and delivery; no command is removed and no setting changes
  meaning. The other pins ETHOS 0.3.0-beta.1 and moves the third-party tools to their latest
  stable releases.
- **The ETHOS and toolchain update stays under `Changed`.** Its `[Unreleased]` entry moves into
  the `0.10.5` section rather than disappearing, since it changes what the repository runs.
- **Tag at the landing.** ETHOS tags the landed head alone; `0.9.0` was not tagged before the next
  version landed and could not be released afterwards.

## Risks / Trade-offs

- A tag cannot be moved or deleted on GitHub, so a mistake in the release needs a new version.
