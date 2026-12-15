## ADDED Requirements

### Requirement: The release branch follows the accepted branch

The declaration SHALL mirror the release branch to the accepted branch, and SHALL name both branches as protected.

#### Scenario: Accepted work is closed out

- **WHEN** accepted closeout advances the accepted branch while `.ethos/release.toml` declares `[release] mirror = "accepted_ff"`
- **THEN** the release branch reaches the accepted head in the same operation and no release tag is created

#### Scenario: A release follows an aligned branch

- **WHEN** a release is selected after the release branch reached the accepted head
- **THEN** the tag `v<version>` is created on that head and neither branch moves

#### Scenario: A move outside an admitted operation

- **WHEN** `refs/heads/main` is written outside accepted closeout and a release, while the declaration protects it
- **THEN** the reference-transaction hook refuses the write and reports that no ref intent admits it
