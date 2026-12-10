# publication Specification

## Purpose

The repository's single declaration of where it is published, which of its release tags are
protected, and which version a release carries.

## Requirements

### Requirement: Publication peers are declared once

The repository SHALL name its publication peers in the `publication` table of `.ethos/release.toml`, and a tool SHALL read peers from no other source.

#### Scenario: Both forges are declared

- **WHEN** `.ethos/release.toml` declares both peers and `ethos publish --ref refs/heads/dev --probe-remote` runs
- **THEN** the command derives a publication request naming both peers instead of reporting `publication_peers_missing`

#### Scenario: A peer without a CI surface declared as `ci_cd`

- **WHEN** a peer declares the `ci_cd` capability and no CI surface file exists
- **THEN** ETHOS reports the missing surface and publishes nothing

### Requirement: Release tags are protected

The declaration SHALL protect the tag namespace that releases use.

#### Scenario: A release tag is created

- **WHEN** the repository releases version `0.1.0` under the declared policy
- **THEN** the tag `v0.1.0` is created and the declaration's `[protected_refs]` names `v*`

### Requirement: The release carries one version

`VERSION`, `pyproject.toml`, `uv.lock` and `CHANGELOG.md` SHALL name the same released version, every release SHALL record its own dated section, and a release whose supported Python range is narrower than the previous release's SHALL name the old and the new range in that section.

#### Scenario: The first release

- **WHEN** the first release is prepared
- **THEN** `VERSION` and `pyproject.toml` read `0.1.0`, `uv.lock` records `0.1.0` for the project, and `CHANGELOG.md` has a `[0.1.0]` section dated the release day

#### Scenario: The locked environment syncs

- **WHEN** the behavior gate runs `uv sync --locked --offline` on the prepared release
- **THEN** the sync completes and the suite runs in the synced environment

#### Scenario: A release after new behaviour landed

- **WHEN** a release follows Changes that added behaviour
- **THEN** `VERSION`, `pyproject.toml` and `uv.lock` read the new version, `CHANGELOG.md` has a section for it dated the release day naming what those Changes added, and the tag `v<version>` is created on the released head

#### Scenario: A release that narrows the supported Python

- **WHEN** `pyproject.toml`'s `requires-python` admits fewer versions than it did at the previous release
- **THEN** the release's `CHANGELOG.md` section names the previous range and the new one, so a person on a version no longer admitted learns it before upgrading

### Requirement: The public entry links the grant

`README.md` SHALL link the license grant the repository distributes under, by a relative destination that resolves to `LICENSE`.

#### Scenario: The paradigm judges the grant's public entry

- **WHEN** the full proof runs on a commit where `LICENSE` is tracked and `README.md` links it
- **THEN** the paradigm reports no `license-entry` gap

### Requirement: The repository describes itself once

`pyproject.toml`'s `description` SHALL be the project's one description, and a forge's project
description SHALL copy it word for word. The first heading of `README.md` SHALL be the display name
`Symphron`, and the README SHALL point to `CHANGELOG.md` for its releases rather than name one.

#### Scenario: The README is read after a release

- **WHEN** a release adds a version and its changelog section
- **THEN** the README still states nothing out of date: its heading is `Symphron` and it names no
  version

#### Scenario: A forge's description is set

- **WHEN** a forge's project description is written or checked
- **THEN** it equals `pyproject.toml`'s `description`
