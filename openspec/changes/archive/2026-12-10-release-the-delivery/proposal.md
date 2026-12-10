## Why

Since `0.2.0`, nine Changes landed. The record now reaches Codex and Hermes as well as Claude Code,
`symphron install` writes, removes and checks every agent's entries and the reply-form block, the
check reports whether Codex and Hermes will run them and which records folder it read, the
extraction reads a Codex session that had a scheduled run, and the supported Python narrowed to 3.14.
All of it is on `dev` and none of it is in a release. `VERSION` still says `0.2.0` and
`CHANGELOG.md`'s `[Unreleased]` is empty, and `ethos land --release` names its tag from the
committed version, so the release cannot be cut until the version and the changelog move together.

## What Changes

- Set the version to `0.3.0` in `VERSION`, `pyproject.toml` and `uv.lock`.
- Record what landed since `0.2.0` in `CHANGELOG.md` under `[0.3.0]`, dated the release day,
  including that the supported Python range narrowed from `>=3.12` to `>=3.14,<3.15`.
- Release the accepted head under the tag `v0.3.0` and publish it to both declared peers.

## Capabilities

### New Capabilities

None: the release records a version of capabilities that already exist.

### Modified Capabilities

- `publication`: a release that narrows the supported Python range names the old and the new range
  in its changelog section.

## Impact

`VERSION`, `pyproject.toml`, `uv.lock` and `CHANGELOG.md` only. No module changes.
