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
