## ADDED Requirements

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
