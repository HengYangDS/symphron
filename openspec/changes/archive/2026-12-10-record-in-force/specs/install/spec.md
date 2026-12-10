## MODIFIED Requirements

### Requirement: The check reports the state without changing it

`--check` SHALL report, per agent, whether the entries and the block are present, whether the
`symphron` command is on `PATH`, and any run whose manifest was not released. It SHALL report every
record through the same state `symphron record status` reports, including a machine that holds hook
entries and no record. It SHALL name, per lifecycle event, the entries at that event that are not
Symphron's. It SHALL change nothing.

#### Scenario: A check after an installation

- **WHEN** `--check` runs after a completed apply
- **THEN** every agent is reported present and the command is reported at its path

#### Scenario: A check with the command missing

- **WHEN** `symphron` is not on `PATH`
- **THEN** the check reports it missing and names the fix, and still changes nothing

#### Scenario: Hook entries and no record

- **WHEN** the check runs on a machine whose agents hold Symphron's entries and whose configuration
  declares no record
- **THEN** it reports that no record is in force and names `symphron record init`

#### Scenario: Another tool holds entries at the same event

- **WHEN** a lifecycle event holds an entry whose command is not `symphron hook <agent>`
- **THEN** the check names that entry, without changing or removing it

## ADDED Requirements

### Requirement: The reply form is compared with its source

With `--reply-form PATH` and a completed apply, `--check` SHALL compare each carrier's block with the
file the apply copied, and with `--output-style PATH` SHALL compare that file with the same source.
A difference or an absent block SHALL be reported with the file and both hashes. A carrier the check
cannot read SHALL be reported as not verified, naming the file to compare by hand.

#### Scenario: A block that matches its source

- **WHEN** the check runs after an apply with `--reply-form` and the block is unchanged
- **THEN** each carrier holding the block is reported as matching

#### Scenario: The source changed after the apply

- **WHEN** the reply-form file's text differs from the block a carrier holds
- **THEN** the check reports the carrier and both hashes, and changes neither file

#### Scenario: An output style named

- **WHEN** `--check --output-style PATH` runs and the file holds the source's text
- **THEN** it is reported as matching, and a difference is reported the same way

#### Scenario: A carrier that cannot be verified

- **WHEN** no output style is named and Claude Code's carrier is the person's own output style
- **THEN** the check reports it as not verified and names the file to compare by hand
