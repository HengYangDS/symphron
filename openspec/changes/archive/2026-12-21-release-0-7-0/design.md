# Design

## Context

`VERSION` is the one place the version is written; `pyproject.toml` reads it and `uv.lock`
does not record it. `[release] mirror = "accepted_ff"` means `main` follows `dev`, and a release
creates the version's tag on the accepted head without moving a branch. GitHub protects `v*`
tags against deletion and update, so a tag once pushed is final.

## Goals / Non-Goals

**Goals:**

- A tag that names what a person installs from the guide, with release notes that list every
  change a person would notice since `0.6.2`.

**Non-Goals:**

- Any change to the package's code or tests.

## Decisions

- **`0.7.0`, a minor version.** Since `0.6.2` the package gains new capabilities (the
  destinations ledger, the items ledger and item commands, applicability selection, the
  generated convention and the screen package), removes the judge sidecar and its commands,
  and changes the human command output. At `0.x`, new capabilities and interface changes are a
  minor bump.
- **The entries are written from the Change proposals.** The eight Changes since `0.6.2` that
  a person would notice give the entries; `positive-contracts` and `selection-equality` add
  tests only and have none, as `coverage-sweep` had none in `0.6.2`.
- **Release after landing.** The tag is created on the accepted head that this change brings,
  by `ethos land --release`, and published with `ethos publish`.

## Risks / Trade-offs

- A tag cannot be moved or deleted on GitHub → a mistake in the release needs a new version.
- The release carries breaking changes: `destinations` removes the judge sidecar and its
  commands, and `screen-surface` changes the human output and the JSON header → the changelog
  states them under Changed and Removed.
