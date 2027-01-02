## ADDED Requirements

### Requirement: A session's history sets live in a companion file

For a Codex log and a Hermes store, the history sets the extraction carries across reads SHALL
live in an append-only companion file beside the place, one JSON entry per line, read and
appended incrementally. The place SHALL hold only a marker that the companion file is used.

#### Scenario: A history set kept in a companion file

- **WHEN** a Codex log or a Hermes store is read with a companion file path
- **THEN** the ids and triggers the read carried before are read from the companion file, the
  place holds a marker that the companion file is used and no list of them, and the entries this
  read added are appended to the companion file once the words are stored

#### Scenario: A place written before the companion file

- **WHEN** a place still holds the history sets and a companion file path is given
- **THEN** the sets are taken from the place and appended to the companion file once

#### Scenario: A companion line cut mid-write

- **WHEN** a line of the companion file is not a JSON list of strings
- **THEN** it is ignored, and the next read appends the entry it carried again
