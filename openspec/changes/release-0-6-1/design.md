# Design

## Context

`VERSION` is the one place the version is written; `pyproject.toml` reads it and `uv.lock` does
not record it. `[release] mirror = "accepted_ff"` means `main` follows `dev`, and a release creates
the version's tag on the accepted head without moving a branch. GitHub protects `v*` tags against
deletion and update, so a tag once pushed is final.

## Goals / Non-Goals

**Goals:**

- A tag that names what a person installs from the guide, with release notes that list every
  change a person would notice since `0.6.0`.

**Non-Goals:**

- Any change to the package's code or tests.

## Decisions

- **`0.6.1`, a patch version.** Since `0.6.0` the package fixed defects without changing any
  user-visible interface or adding a capability; every W1–W6 item is a fix or a documentation
  correction. At `0.x` a release that only fixes is a patch bump.
- **The entries are written from the Change proposals.** Each Change archived since `0.6.0`
  (`record-config-fixes`, `install-hooks-fixes`, `extraction-fixes`, `ledger-state-fixes`,
  `docs-toolchain-fixes`, `test-truth`) added its own proposal; the changelog entries summarise
  what a person would notice from each.
- **Release after landing.** The tag is created on the accepted head that this change brings, by
  `ethos land --release`, and published with `ethos publish`.

## Risks / Trade-offs

- A tag cannot be moved or deleted on GitHub → a mistake in the release needs a new version.
