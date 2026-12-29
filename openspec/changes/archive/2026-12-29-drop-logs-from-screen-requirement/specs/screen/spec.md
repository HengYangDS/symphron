## MODIFIED Requirements

### Requirement: Only the screen package writes the screen

Screen output SHALL be written only by the `screen` capability package; every other module
SHALL hand it a result value.

#### Scenario: Another module writes the screen directly

- **WHEN** the suite runs after a module under `src/symphron/` outside `screen/` calls `print`,
  `sys.stdout.write` or `sys.stderr.write`
- **THEN** the shape test fails and names the module and the line
