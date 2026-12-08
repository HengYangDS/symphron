# install Specification

## Purpose

One command that installs, checks and uninstalls what Symphron writes into each agent's own
configuration: the delivery hook entries that call `symphron hook <agent>`, and the reply-form
block the person supplies, without overwriting what someone else owns.

## Requirements

### Requirement: The install plans before it writes

`symphron install` with no operation SHALL report every file, entry and block that an apply would
touch, per agent, and SHALL write nothing.

#### Scenario: A plan over a machine with all three agents

- **WHEN** the command runs with no operation
- **THEN** it prints one line per agent naming the file and each change, and no file's bytes or
  modification time change

#### Scenario: An agent whose configuration is absent

- **WHEN** an agent's configuration file does not exist
- **THEN** the plan reports the agent as absent and would write nothing for it

### Requirement: The install writes only what it owns

An apply SHALL add only entries whose command is exactly `symphron hook <agent>` and only the text
between Symphron's markers, preserve every other tool's entries and values, and write nothing into
a file it cannot read as its format or whose reply-form markers do not pair, naming that file
instead.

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

### Requirement: A failed run restores what it wrote

Before its first write an apply SHALL record each touched file's bytes and hash under a numbered
run directory, and a failure part-way SHALL restore every file of the run and release the run
directory.

#### Scenario: A write fails part-way

- **WHEN** writing one agent's file fails after another file was written
- **THEN** every file the run touched holds its recorded bytes again and the run directory is gone

### Requirement: The uninstall removes only what the run wrote and verifies the result

`--uninstall` SHALL remove the entries and blocks the run's manifest records, restore nothing it
did not write, and check each file's SHA-256 against the recorded before-hash; a mismatch SHALL be
reported, not forced.

#### Scenario: A completed installation is uninstalled

- **WHEN** `--uninstall` runs against a run's manifest
- **THEN** each touched file holds its recorded before-hash again, the person's records and other
  agents' entries are unchanged, and the run directory is released

#### Scenario: The file changed after installation

- **WHEN** a touched file's hash differs from the recorded before-hash after removal
- **THEN** the command reports the mismatch with the file and both hashes and leaves the file as
  it is

### Requirement: The reply form lands as one marked block from the person's file

With `--reply-form PATH` an apply SHALL write the file's text as one block between Symphron's
markers into each carrier that holds text blocks, and SHALL carry no copy of that text itself.

#### Scenario: A block is written

- **WHEN** the apply runs with `--reply-form` and a carrier's file exists
- **THEN** the file holds the text between the markers, and the rest of the file is unchanged

#### Scenario: No reply-form file is named

- **WHEN** the command runs without `--reply-form`
- **THEN** no block is written, removed or read

### Requirement: The check reports the state without changing it

`--check` SHALL report, per agent, whether the entries and the block are present, whether the
`symphron` command is on `PATH`, whether Hermes is unsupported by this version, and any run whose
manifest was not released; it SHALL change nothing.

#### Scenario: A check after an installation

- **WHEN** `--check` runs after a completed apply
- **THEN** each supported agent is reported present and the command is reported at its path

#### Scenario: A check with the command missing

- **WHEN** `symphron` is not on `PATH`
- **THEN** the check reports it missing and names the fix, and still changes nothing
