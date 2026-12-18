# Design

## Context

`VERSION` is the one place the version is written; `pyproject.toml` reads it and `uv.lock` does
not record it. `[release] mirror = "accepted_ff"` means `main` follows `dev`, and a release creates
the version's tag on the accepted head without moving a branch. GitHub protects `v*` tags against
deletion and update, so a tag once pushed is final.

## Goals / Non-Goals

**Goals:**

- A tag that names what a person installs from the guide, with release notes that list every
  change a person would notice since `0.6.1`.

**Non-Goals:**

- Any change to the package's code or tests.

## Decisions

- **`0.6.2`, a patch version.** Since `0.6.1` the package's code is unchanged; the guides, the
  README indexes and the repository toolchain changed, and the suite gained tests. At `0.x` a
  release without a new capability or an interface change is a patch bump.
- **The entries are written from the Change proposals.** `toolchain-pin-and-docs` gives the
  entries; `coverage-sweep` adds tests only and has none, as `test-truth` had none in `0.6.1`.
- **Release after landing.** The tag is created on the accepted head that this change brings, by
  `ethos land --release`, and published with `ethos publish`.

## Risks / Trade-offs

- A tag cannot be moved or deleted on GitHub → a mistake in the release needs a new version.
