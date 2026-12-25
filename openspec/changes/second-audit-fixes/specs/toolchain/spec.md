## ADDED Requirements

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
