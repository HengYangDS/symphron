## 1. The version and the changelog

- [x] 1.1 Set `VERSION`, `pyproject.toml` and `uv.lock` to `0.3.0`; done when all three read `0.3.0` and `uv lock --check` passes. (2026-12-10: all three read `0.3.0`; `uv lock` updated the project entry from v0.2.0 to v0.3.0 and `uv lock --check` passes.)
- [x] 1.2 Write the `[0.3.0]` section in `CHANGELOG.md`, dated the release day, naming what the nine landed Changes added and, under `Changed`, the Python range narrowing from `>=3.12` to `>=3.14,<3.15`; done when the section exists and `[Unreleased]` is empty. (2026-12-10: dated 2026-12-10, four items under `Added`, three under `Changed`, the first naming both ranges; `[Unreleased]` is empty.)

## 2. Close

- [x] 2.1 `openspec validate --all --strict` passes and the change is archived into `openspec/specs/`.
