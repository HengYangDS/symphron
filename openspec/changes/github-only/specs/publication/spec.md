## ADDED Requirements

### Requirement: The public repository is the one publication peer

The repository SHALL name its publication peers in the `publication` table of `.ethos/release.toml`, and a tool SHALL read peers from no other source. The table SHALL name exactly one peer, the public GitHub repository, with the role `public_distribution`.

#### Scenario: The one peer is declared

- **WHEN** `.ethos/release.toml` declares the GitHub peer alone and `ethos publish --ref refs/heads/dev --probe-remote` runs
- **THEN** the command derives a publication request naming that one peer instead of reporting `publication_peers_missing`

#### Scenario: A peer without a CI surface declared as `ci_cd`

- **WHEN** a peer declares the `ci_cd` capability and no CI surface file exists
- **THEN** ETHOS reports the missing surface and publishes nothing

## REMOVED Requirements

### Requirement: Publication peers are declared once

**Reason**: The repository keeps one forge, the public GitHub repository; the GitLab peer is dropped.
**Migration**: Read the repository at the public GitHub repository, which already holds every branch and tag the GitLab copy held.
