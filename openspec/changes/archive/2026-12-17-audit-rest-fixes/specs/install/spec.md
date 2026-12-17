## MODIFIED Requirements

### Requirement: The install writes only what it owns

An apply SHALL add only entries whose command is exactly `symphron hook <agent>` and only the text
between Symphron's markers, preserve every other tool's entries and values, and write nothing into
a file it cannot read as its format or whose reply-form markers do not pair, naming that file
instead. A hook event whose value is not a list of matcher groups SHALL be reported as a fault of
its file, not raised as an unexpected error.

#### Scenario: A free location

- **WHEN** the agent's configuration holds no Symphron entry for an event
- **THEN** the apply adds one entry and preserves every other entry and value

#### Scenario: Other tools hold entries

- **WHEN** the event already holds entries of other tools
- **THEN** the apply adds Symphron's entry beside them and their entries and values stay as they
  were

#### Scenario: The configuration cannot be read

- **WHEN** a configuration file is not valid JSON or a reply-form block's markers do not pair
- **THEN** nothing in that file changes, the file is named in the report, and the other files of
  the run are still written

#### Scenario: A hook event that is not a list

- **WHEN** a configuration file is valid JSON and a hook event holds `null` or another value that
  is not a list of matcher groups
- **THEN** the plan refuses the file, the check reports its entries unreadable, the apply writes
  nothing into it and reports it refused, and none of them raises an unexpected error

### Requirement: A failed run restores what it wrote

Before its first write an apply SHALL record each touched file's bytes and hash under a numbered
run directory, and a failure part-way SHALL restore every file of the run and release the run
directory. When a file cannot be restored, the run directory and the backups it holds SHALL stay
in place, and the fault SHALL name the paths that could not be restored.

#### Scenario: A write fails part-way

- **WHEN** writing one agent's file fails after another file was written
- **THEN** every file the run touched holds its recorded bytes again and the run directory is gone

#### Scenario: A restore fails

- **WHEN** a write fails part-way and restoring one of the files it wrote fails as well
- **THEN** the fault names the path that could not be restored, and the run directory with its
  recorded bytes is still there

#### Scenario: An unexpected error part-way

- **WHEN** an apply raises an error other than a write error after another file was written
- **THEN** every file the run touched holds its recorded bytes again, the run directory is gone,
  and the fault names the error

### Requirement: The uninstall removes only what the run wrote and verifies the result

`--uninstall` SHALL remove the entries and blocks the run's manifest records, restore nothing it
did not write, and check each file's SHA-256 against the recorded before-hash; a mismatch SHALL be
reported, not forced. An error while removing or reading one item SHALL be reported for that item,
and the remaining items SHALL still be processed.

#### Scenario: A completed installation is uninstalled

- **WHEN** `--uninstall` runs against a run's manifest
- **THEN** each touched file holds its recorded before-hash again, the person's records and other
  agents' entries are unchanged, and the run directory is released

#### Scenario: The file changed after installation

- **WHEN** a touched file's hash differs from the recorded before-hash after removal
- **THEN** the command reports the mismatch with the file and both hashes and leaves the file as
  it is

#### Scenario: One item raises while uninstalling

- **WHEN** removing or checking one item raises an error, such as a file that cannot be read
- **THEN** the report names that file and the error, the run directory stays, and every other
  item is still removed and checked
