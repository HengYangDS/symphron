## MODIFIED Requirements

### Requirement: The delivery hook acts only where it is enabled

The Codex delivery hook SHALL produce output and write its log only when the session's working directory is inside a directory the person has enabled.

#### Scenario: A session in an enabled directory

- **WHEN** a lifecycle event runs in a session whose working directory is inside an enabled directory
- **THEN** the hook logs the event, its source and the session, and prints only the output the other requirements of this capability state for that event

#### Scenario: A session elsewhere

- **WHEN** a lifecycle event runs in a session whose working directory is not inside an enabled directory
- **THEN** the hook prints nothing and writes nothing
