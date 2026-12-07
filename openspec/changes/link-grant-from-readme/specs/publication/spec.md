## ADDED Requirements

### Requirement: The public entry links the grant

`README.md` SHALL link the license grant the repository distributes under, by a relative destination that resolves to `LICENSE`.

#### Scenario: The paradigm judges the grant's public entry

- **WHEN** the full proof runs on a commit where `LICENSE` is tracked and `README.md` links it
- **THEN** the paradigm reports no `license-entry` gap
