## MODIFIED Requirements

### Requirement: The release carries one version

`VERSION` and `CHANGELOG.md` SHALL name the same released version, every release SHALL record its own dated section, and a release whose supported Python range is narrower than the previous release's SHALL name the old and the new range in that section. The installed command SHALL state the version of its release when asked, and SHALL say so when no installed package names one.

#### Scenario: The first release

- **WHEN** the first release is prepared
- **THEN** `VERSION` reads `0.1.0` and `CHANGELOG.md` has a `[0.1.0]` section dated the release day

#### Scenario: The locked environment syncs

- **WHEN** the behavior gate runs `uv sync --locked --offline` on the prepared release
- **THEN** the sync completes and the suite runs in the synced environment

#### Scenario: A release after new behaviour landed

- **WHEN** a release follows Changes that added behaviour
- **THEN** `VERSION` reads the new version, `CHANGELOG.md` has a section for it dated the release day naming what those Changes added, and the tag `v<version>` is created on the released head

#### Scenario: A release that narrows the supported Python

- **WHEN** `pyproject.toml`'s `requires-python` admits fewer versions than it did at the previous release
- **THEN** the release's `CHANGELOG.md` section names the previous range and the new one, so a person on a version no longer admitted learns it before upgrading

#### Scenario: The installed command names its release

- **WHEN** a person runs `symphron --version` after installing a release
- **THEN** it prints `symphron` and the version that release's `VERSION` names, and exits 0

#### Scenario: The command runs from a tree that is not installed

- **WHEN** `symphron --version` runs where no installed package metadata names its version
- **THEN** it prints that the version is unknown and why, and exits 1

## ADDED Requirements

### Requirement: The version is written in one place

`pyproject.toml` SHALL declare the version dynamic and take it from `VERSION`, and `uv.lock` SHALL record no version for the project, so that a release changes the version in `VERSION` alone.

#### Scenario: The version has one source

- **WHEN** `VERSION` names a new version
- **THEN** the built package's metadata names that version, and `uv lock --check` passes without a new lock
