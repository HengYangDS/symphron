## ADDED Requirements

### Requirement: The supported interpreter range is declared once

`pyproject.toml`'s `requires-python` SHALL declare the supported interpreter range, `>=3.14,<3.15`.
The mise toolchain SHALL pin one Python release inside that range, and the suite, the proof and
`uv.lock` SHALL be produced with that interpreter.

#### Scenario: The check runs

- **WHEN** `mise run check` runs from the repository root
- **THEN** `uv lock --check` passes and the suite runs on the pinned 3.14 interpreter

#### Scenario: An interpreter outside the range

- **WHEN** an installer resolves the package for Python 3.12 or 3.15
- **THEN** the package's metadata refuses that interpreter
