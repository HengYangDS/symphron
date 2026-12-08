## MODIFIED Requirements

### Requirement: The release carries one version

`VERSION`, `pyproject.toml`, `uv.lock` and `CHANGELOG.md` SHALL name the same released version, and every release SHALL record its own dated section.

#### Scenario: The first release

- **WHEN** the first release is prepared
- **THEN** `VERSION` and `pyproject.toml` read `0.1.0`, `uv.lock` records `0.1.0` for the project, and `CHANGELOG.md` has a `[0.1.0]` section dated the release day

#### Scenario: The locked environment syncs

- **WHEN** the behavior gate runs `uv sync --locked --offline` on the prepared release
- **THEN** the sync completes and the suite runs in the synced environment

#### Scenario: A release after new behaviour landed

- **WHEN** a release follows Changes that added behaviour
- **THEN** `VERSION`, `pyproject.toml` and `uv.lock` read the new version, `CHANGELOG.md` has a section for it dated the release day naming what those Changes added, and the tag `v<version>` is created on the released head
