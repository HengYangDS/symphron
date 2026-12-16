# Design

## Context

`VERSION` is the one place the version is written; `pyproject.toml` reads it and `uv.lock` does not
record it. `[release] mirror = "accepted_ff"` means `main` follows `dev`, and a release creates the
version's tag on the accepted head without moving a branch. GitHub protects `v*` tags against
deletion and update, so a tag once pushed is final.

## Goals / Non-Goals

**Goals:**

- A tag that names what a person installs from the guide, with release notes that list every change
  a person would notice since `0.4.0`.

**Non-Goals:**

- Any change to the package's code or tests.

## Decisions

- **`0.5.0`, a minor version.** Since `0.4.0` the package added commands and behaviour (the judge,
  its review, the item defects) and changed what an update reads; at `0.x` such a release raises the
  minor version.
- **Two entries `[Unreleased]` lacked.** The status report's item defects (Change
  `record-body-defects`) and the plugin command's class (Change `criteria-plugin-origin`) changed
  what a person sees and were not named. The other Changes archived since `0.4.0` are named already,
  or change only the repository's rules, tests or publication.
- **Release after landing.** The tag is created on the accepted head that this change brings, by
  `ethos land --release`, and published with `ethos publish`.

## Risks / Trade-offs

- A tag cannot be moved or deleted on GitHub → a mistake in the release needs a new version, so the
  notes are checked against the Changes before the full proof.
