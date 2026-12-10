## ADDED Requirements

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
