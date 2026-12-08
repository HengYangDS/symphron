## Why

The record now reads its own body, computes the agreement state of every reading, projects itself to an agent and reaches Claude Code at each turn; all of that is on `dev` and none of it is in a release. `VERSION` still says `0.1.0`, `CHANGELOG.md`'s `[Unreleased]` is empty, and `ethos land --release` names its tag from the committed version, so the release cannot be cut until the version and the changelog move together.

## What Changes

- Set the version to `0.2.0` in `VERSION`, `pyproject.toml` and `uv.lock`.
- Record the three landed Changes in `CHANGELOG.md` under `[0.2.0]`, dated the release day.
- Release the accepted head under the tag `v0.2.0` and publish it to both declared peers.

## Capabilities

### New Capabilities

None: the release records versions of a capability that already exists.

### Modified Capabilities

- `publication`: the release carries one version, and a later release records its own date and changes.

## Impact

`VERSION`, `pyproject.toml`, `uv.lock` and `CHANGELOG.md` only. No module changes.
