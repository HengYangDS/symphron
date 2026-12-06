# delivery Specification

## Purpose

Puts the record's view in front of a coding agent's session at the lifecycle moments the
agent offers, and reports plainly whether that delivery happens where it is enabled.

## Requirements

### Requirement: The delivery hook acts only where it is enabled

The Codex delivery hook SHALL produce output and write its log only when the session's working directory is inside a directory the person has enabled.

#### Scenario: A session in an enabled directory

- **WHEN** a lifecycle event runs in a session whose working directory is inside an enabled directory
- **THEN** the hook prints one line naming the event and its source, and logs the event, its source and the session

#### Scenario: A session elsewhere

- **WHEN** a lifecycle event runs in a session whose working directory is not inside an enabled directory
- **THEN** the hook prints nothing and writes nothing

### Requirement: The delivery hook never blocks a turn

The Codex delivery hook SHALL exit successfully without output when it cannot read its input or its settings.

#### Scenario: Input that cannot be read

- **WHEN** the hook receives input that is not the expected payload
- **THEN** it exits successfully and prints nothing
