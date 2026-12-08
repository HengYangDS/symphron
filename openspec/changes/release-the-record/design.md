## Context

The publication capability of `publish-first-release` fixed where the repository is published and that `VERSION`, `pyproject.toml`, `uv.lock` and `CHANGELOG.md` name one version. `ethos land --release` reads the tag name from the committed version (`release_tag_policy`), and its prestate rule requires the release ref's head to be the previous release head and an ancestor of the accepted head (`release_exact_coordinates_required`, `release_ref_prestate_stale`).

## Goals / Non-Goals

**Goals:** one version in every file that names it, a changelog section for `0.2.0` that says what the three landed Changes added, and a release cut by `ethos land --release` under `v0.2.0` and published to both peers.

**Non-Goals:** a release automation, a version-bump tool, and any change to what the product does.

## Decisions

- **The version is 0.2.0.** Three Changes added behaviour without removing any (the record body, the agreement state, the projection, the delivery), which is a minor release under Semantic Versioning.
- **The changelog names the four pieces and their evidence.** Keep a Changelog's `Added` section lists what a reader can now do; `Changed` names the one behaviour that changed (storing words scans only what is new).
- **The release coordinates are the previous release head and the accepted head.** `--release-head` is the head the release ref already holds (the accepted head of the last release, `a806e5e`), and `--expect-head` is the accepted head being released; both are read from the repository, not guessed.

## Risks / Trade-offs

- A release tag is immutable once signed and published → the version and the changelog are checked by the proof before the tag is cut; a wrong tag needs a re-tag, which is a separate, explicit operation.
- `uv.lock` records the project version → it is regenerated with `uv lock` after `pyproject.toml` changes, not edited by hand.

## The release is an operation, not a task

As with `publish-first-release`, the Change carries the version and the changelog; `ethos land --release --expect-head <the landed head> --release-head a806e5e` cuts `v0.2.0` after it lands, and `ethos publish --ref refs/tags/v0.2.0` publishes it to both peers. No task records that operation, because the archive gate runs before it and a tick written in advance would be false.
