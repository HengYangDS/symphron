## MODIFIED Requirements

### Requirement: The release carries one version

`VERSION`, `pyproject.toml`, `uv.lock` and `CHANGELOG.md` SHALL name the same released version.

#### Scenario: The first release

- **WHEN** the first release is prepared
- **THEN** `VERSION` and `pyproject.toml` read `0.1.0`, `uv.lock` records `0.1.0` for the project, and `CHANGELOG.md` has a `[0.1.0]` section dated the release day

#### Scenario: The locked environment syncs

- **WHEN** the behavior gate runs `uv sync --locked --offline` on the prepared release
- **THEN** the sync completes and the suite runs in the synced environment
