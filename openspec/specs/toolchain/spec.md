# toolchain Specification

## Purpose

Declares the platforms the repository's locked toolchain supports, so that the tool lock holds entries for exactly the platforms releases and checks run on.

## Requirements

### Requirement: The locked toolchain covers the supported platforms only

The repository SHALL declare once which platforms its locked toolchain supports, and the tool lock SHALL hold entries for exactly those platforms: `linux-arm64`, `linux-x64` and `macos-arm64`.

#### Scenario: The lock is regenerated

- **WHEN** `mise lock` runs from the repository root with no platform flags
- **THEN** every locked tool has entries for `linux-arm64`, `linux-x64` and `macos-arm64` and for no other platform

#### Scenario: A Windows entry would enter the lock

- **WHEN** the lock is read after any regeneration
- **THEN** it contains no `windows` platform entry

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

### Requirement: The check runs the static lint

`mise run check` SHALL run `ruff check` with the locked `ruff`, `--isolated`, `--no-cache`,
`--ignore-noqa` and the rule set `E`, `F`, `B`, `I`, `UP` at line length 100 and target `py314`
over `src` and `tests` before the suite. A lint finding SHALL fail the check.

#### Scenario: A lint finding stops the check

- **WHEN** `mise run check` runs on a tree whose `src` or `tests` has a finding of that rule set
- **THEN** the lint step fails and the suite does not run

#### Scenario: A clean tree passes the check

- **WHEN** `mise run check` runs on a tree with no lint finding
- **THEN** the lint step passes and the rest of the check runs
