# publication Specification

## Purpose

The repository's single declaration of where it is published, which of its release tags are
protected, and which version a release carries.

## Requirements

### Requirement: Release tags are protected

The declaration SHALL protect the tag namespace that releases use.

#### Scenario: A release tag is created

- **WHEN** the repository releases version `0.1.0` under the declared policy
- **THEN** the tag `v0.1.0` is created and the declaration's `[protected_refs]` names `v*`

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

### Requirement: The public entry links the grant

`README.md` SHALL link the license grant the repository distributes under, by a relative destination that resolves to `LICENSE`.

#### Scenario: The paradigm judges the grant's public entry

- **WHEN** the full proof runs on a commit where `LICENSE` is tracked and `README.md` links it
- **THEN** the paradigm reports no `license-entry` gap

### Requirement: The repository describes itself once

`pyproject.toml`'s `description` SHALL be the project's one description, and a forge's project
description SHALL copy it word for word. The first heading of `README.md` SHALL be the display name
`Symphron`, and the README SHALL point to `CHANGELOG.md` for its releases rather than name one. The
README SHALL name the public distribution location and SHALL NOT carry another publication peer's
project path.

#### Scenario: The README is read after a release

- **WHEN** a release adds a version and its changelog section
- **THEN** the README still states nothing out of date: its heading is `Symphron` and it names no
  version

#### Scenario: A forge's description is set

- **WHEN** a forge's project description is written or checked
- **THEN** it equals `pyproject.toml`'s `description`

#### Scenario: The README is read on the public peer

- **WHEN** the README is read on GitHub
- **THEN** it names no other peer's project path, and every location it names is one a public
  reader can open

### Requirement: The guide and the worked case are published in each language

The repository SHALL publish a guide and a worked case under `docs/<language>/` for English and
Chinese, with the same files in each language. `README.md` SHALL link both guides instead of
repeating their steps, a guide SHALL name no version, and every relative link in them SHALL resolve
to a file in the repository.

#### Scenario: The two languages hold the same files

- **WHEN** the suite reads `docs/en/` and `docs/zh/`
- **THEN** both hold the same file names, among them `guide.md` and `case.md`

#### Scenario: The README points to the guides

- **WHEN** the suite reads `README.md`
- **THEN** it links `docs/en/guide.md` and `docs/zh/guide.md`, and holds no `symphron install`
  command of its own

#### Scenario: A release does not date the guide

- **WHEN** a guide is read after any release
- **THEN** it names no version number, and points to `CHANGELOG.md` for the tags

### Requirement: The worked case shows what the product prints

Every projection line a worked case shows SHALL be a line Symphron's projection prints for the
case's record and ledgers at that step, so that a change to the projection changes the case in the
same Change.

#### Scenario: The projection changes its wording

- **WHEN** a Change alters a line of the projection and leaves a case as it was
- **THEN** the suite fails, naming the language, the step and the line the case no longer shows

### Requirement: The version is written in one place

`pyproject.toml` SHALL declare the version dynamic and take it from `VERSION`, and `uv.lock` SHALL record no version for the project, so that a release changes the version in `VERSION` alone.

#### Scenario: The version has one source

- **WHEN** `VERSION` names a new version
- **THEN** the built package's metadata names that version, and `uv lock --check` passes without a new lock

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

### Requirement: The public repository is the one publication peer

The repository SHALL name its publication peers in the `publication` table of `.ethos/release.toml`, and a tool SHALL read peers from no other source. The table SHALL name exactly one peer, the public GitHub repository, with the role `public_distribution`.

#### Scenario: The one peer is declared

- **WHEN** `.ethos/release.toml` declares the GitHub peer alone and `ethos publish --ref refs/heads/dev --probe-remote` runs
- **THEN** the command derives a publication request naming that one peer instead of reporting `publication_peers_missing`

#### Scenario: A peer without a CI surface declared as `ci_cd`

- **WHEN** a peer declares the `ci_cd` capability and no CI surface file exists
- **THEN** ETHOS reports the missing surface and publishes nothing

### Requirement: A published release has a release page

The public peer SHALL carry a release page for each published release tag, titled
`Symphron <version>`, marked neither draft nor prerelease, targeting the release branch, whose
body is that release's `CHANGELOG.md` section, and carrying no distribution assets.

#### Scenario: A release tag is published to the public peer

- **WHEN** the tag `v<version>` is published to the public peer
- **THEN** the public peer has a release page for that tag, titled `Symphron <version>`, marked
  neither draft nor prerelease, targeting the release branch, whose body is the section
  `CHANGELOG.md` records for `<version>`

#### Scenario: The release page carries no files

- **WHEN** the release page for a version is read
- **THEN** it has no attached assets
