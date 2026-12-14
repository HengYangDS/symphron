## Why

The version is written in three places: `VERSION`, `pyproject.toml` and the project's entry in `uv.lock`. Each release edits all three, and nothing but the person preparing it keeps `uv.lock` in step: `ethos land --release` compares `VERSION` with `pyproject.toml` and does not read the lockfile. One fact has one source; the other two should be derived from it.

## What Changes

- `pyproject.toml` declares the version dynamic and takes it from `VERSION` through hatchling's own regex version source; it names no version of its own.
- `uv.lock` records no version for the project (uv writes it as dynamic), so a release changes `VERSION` and `CHANGELOG.md` and nothing else, and the lockfile needs no new lock for it.
- The requirement "The release carries one version" names `VERSION` and `CHANGELOG.md` only, and a new requirement, "The version is written in one place", states the derivation.
- A test holds `pyproject.toml` to that form and checks that the declared pattern reads the version `VERSION` holds.
- `CHANGELOG.md` gains the `[Unreleased]` entries for this change and for `status-in-local-time`, which landed without one.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `publication`: the release's version is written once, in `VERSION`.

## Impact

- `pyproject.toml`, `uv.lock`, `CHANGELOG.md`, `tests/test_packaging.py`.
- No runtime code changes; the Python range (`>=3.14,<3.15`) does not change; the built package's version is the same `0.4.0`.
