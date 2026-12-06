## Why

The repository now carries its first usable piece — extraction for three agents and the delivery check — and is ready for a first release. ETHOS reads a repository's publication peers from one declaration and from nowhere else; this repository has none, so `ethos publish` reports `publication_peers_missing`, and `ethos land --release` cannot read a release binding. The declaration and the release coordinates must exist before either command runs.

## What Changes

- Declare the repository's two publication peers in `.ethos/release.toml`: GitLab in the group, private, and GitHub public, both carrying the repository and publication capabilities; protect release tags matching `v*`.
- Set the version to `0.1.0` in `VERSION` and `pyproject.toml`, and record the first release in `CHANGELOG.md`.
- State in `README.md` where the repository is published, replacing the sentence that nothing is published under this name.

## Capabilities

### New Capabilities

- `publication`: the repository's single declaration of its publication peers, its protected release tags, and the version a release carries.

### Modified Capabilities

None.

## Impact

New file `.ethos/release.toml`; edited `VERSION`, `pyproject.toml`, `CHANGELOG.md` and `README.md`. Publishing pushes `dev` to both forges and a `v0.1.0` tag to both; the GitHub repository is public. Out of scope: continuous integration on either forge, signing keys, and a published package distribution.
