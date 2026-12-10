## MODIFIED Requirements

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
