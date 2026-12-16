## ADDED Requirements

### Requirement: A file the product keeps is replaced in one step

Every file the product writes whole SHALL be replaced in one step, with its new content on disk
before it replaces the old, so that a reader sees the old content or the new and never a part.

#### Scenario: A write that fails

- **WHEN** the new content cannot be written or cannot replace the old
- **THEN** the old content stays as it was and no scratch file is left beside it

### Requirement: A replaced file keeps its link and its permission bits

When the product replaces a file that is a symbolic link, it SHALL write the file the link points
to and keep the link. A file that exists SHALL keep its permission bits, and a file the product
creates SHALL be readable and writable only by its owner.

#### Scenario: A configuration kept as a link

- **WHEN** the configuration file is a symbolic link to a file elsewhere and `record init` or
  `record extend` writes it
- **THEN** the configuration file is still that link, and the file it points to holds the new
  declaration

#### Scenario: A configuration with its own permission bits

- **WHEN** the configuration file exists with permission bits the person chose and the product
  writes it
- **THEN** it keeps those permission bits

#### Scenario: A file the product creates

- **WHEN** the product writes a configuration, adoption note, head, status, cursor, place or
  delivery log that did not exist
- **THEN** only its owner can read or write it
