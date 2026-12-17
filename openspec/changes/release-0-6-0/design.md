# Design

## Context

`VERSION` is the one place the version is written; `pyproject.toml` reads it and `uv.lock` does
not record it. `[release] mirror = "accepted_ff"` means `main` follows `dev`, and a release creates
the version's tag on the accepted head without moving a branch. GitHub protects `v*` tags against
deletion and update, so a tag once pushed is final.

## Goals / Non-Goals

**Goals:**

- A tag that names what a person installs from the guide, with release notes that list every
  change a person would notice since `0.5.0`.

**Non-Goals:**

- Any change to the package's code or tests.

## Decisions

- **`0.6.0`, a minor version.** Since `0.5.0` the package changed what a person sees: the judge
  and the stores redact secret text before it leaves or is stored, a stalled or failing update no
  longer loses words, records and installer files are checked and restored safely, and the old
  plugins are removed. At `0.x` such a release raises the minor version.
- **The entries are moved as they stand.** Each Change archived since `0.5.0` (`audit-fixes`,
  `audit-leftovers`, `root-fixes`, `secret-exits-stalls`, `remaining-must-fixes`,
  `audit-rest-fixes`) added its own entries to `[Unreleased]`; the section was checked against
  their proposals and every change a person would notice is named.
- **Release after landing.** The tag is created on the accepted head that this change brings, by
  `ethos land --release`, and published with `ethos publish`.

## Risks / Trade-offs

- A tag cannot be moved or deleted on GitHub → a mistake in the release needs a new version, so
  the notes are checked against the Changes before the full proof.
