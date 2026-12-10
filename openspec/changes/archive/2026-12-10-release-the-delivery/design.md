## Context

`ethos land --release` reads the tag name from the committed version, and its prestate rule requires
the release ref's head to be the previous release head and an ancestor of the accepted head. The
previous release is `v0.2.0` on `89ae8aa`. Since then nine Changes landed: three that deliver the
record to Codex and Hermes and install it (`deliver-to-hermes`, `deliver-to-codex`,
`install-command`), three that refine the install (`install-hermes-hooks`, `check-hook-trust`,
`hermes-gateway-environment`), one that reads scheduled Codex runs (`codex-automation-run`), one
that narrows the Python range (`python-314`), and one that settles the description
(`name-and-description`).

## Goals / Non-Goals

**Goals:** one version in every file that names it, a `[0.3.0]` section that says what landed and
that the supported Python narrowed, and a release cut by `ethos land --release` under `v0.3.0` and
published to both peers.

**Non-Goals:** a release automation, a version-bump tool, and any change to what the product does.

## Decisions

- **The version is 0.3.0.** Behaviour was added (Codex and Hermes delivery, the install command), and
  the supported Python narrowed, which is incompatible for a person on 3.12 or 3.13. Before 1.0.0,
  Semantic Versioning lets a minor release carry that, and the changelog names it.
- **The narrowed range is named in the changelog, under `Changed`.** It is the one thing a person
  upgrading must know before installing; the publication requirement now says so for every release.
- **The release coordinates are read, not guessed.** `--release-head` is the head the release ref
  holds (`89ae8aa`), and `--expect-head` is the accepted head being released.

## Risks / Trade-offs

- A release tag is immutable once signed and published → the version and the changelog are checked by
  the proof before the tag is cut.
- `uv.lock` records the project version → it is regenerated with `uv lock` after `pyproject.toml`
  changes, not edited by hand.

## The release is an operation, not a task

As with `release-the-record`, the Change carries the version and the changelog; `ethos land --release`
cuts `v0.3.0` after it lands, and `ethos publish` publishes it. No task records that operation,
because the archive gate runs before it and a tick written in advance would be false.
