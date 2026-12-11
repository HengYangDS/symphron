## MODIFIED Requirements

### Requirement: The check reports the state without changing it

`--check` SHALL report, per agent, whether the entries and the block are present, whether the
`symphron` command is on `PATH`, and any run whose manifest was not released. It SHALL report every
record through the state `symphron record status` reports, printing a record's item count, expiry
and body hash unless it holds a fault, which it prints instead. It SHALL name, per event, the
entries there that are not Symphron's. It SHALL change nothing.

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

#### Scenario: A record in force

- **WHEN** the check runs on a machine whose configuration declares a record whose body it can read
- **THEN** that record's line holds its item count, its expiry and the body's current hash, and no
  empty value in place of them

#### Scenario: A record whose body cannot be read

- **WHEN** a declared record's body has gone or cannot be parsed
- **THEN** that record's line names the fault, and no item count is printed for it

#### Scenario: Another tool holds entries at the same event

- **WHEN** a lifecycle event holds an entry whose command is not `symphron hook <agent>`
- **THEN** the check names that entry, without changing or removing it
