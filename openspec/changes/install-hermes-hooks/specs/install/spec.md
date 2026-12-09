## ADDED Requirements

### Requirement: Hermes's hook entries are written as YAML lines the command owns

The command SHALL write Hermes's two delivery entries — `pre_llm_call` and `post_llm_call`, each
the command `symphron hook hermes` with a timeout — into the `hooks:` mapping of
`~/.hermes/config.yaml`, beside whatever entries another tool already holds there, and SHALL remove
only those entries, and the event keys its own run created, on uninstall.

#### Scenario: An entry is added beside a foreign one

- **WHEN** the apply runs and Hermes's `pre_llm_call` already holds another tool's entry
- **THEN** that entry stays as it was and Symphron's entry is added to the same list

#### Scenario: An event is absent

- **WHEN** the apply runs and `hooks:` has no `post_llm_call`
- **THEN** the event is created with Symphron's one entry inside the `hooks:` block, and every other
  line of the file is unchanged

#### Scenario: A structure the editor cannot account for

- **WHEN** the file's `hooks:` value is not a block mapping, an event's value is not a block list, a
  second `hooks:` key exists, or the block is indented with tabs
- **THEN** that file's item is refused with a line naming the file, and nothing at that file is
  written

#### Scenario: An uninstall after the file drifted

- **WHEN** the file changed after the run, so its recorded bytes cannot be restored
- **THEN** the uninstall removes only Symphron's two entries and the event keys the run created, and
  reports the file with its recorded and current hashes

## MODIFIED Requirements

### Requirement: The check reports the state without changing it

`--check` SHALL report, per agent, whether the entries and the block are present, whether the
`symphron` command is on `PATH`, and any run whose manifest was not released; it SHALL change
nothing.

#### Scenario: A check after an installation

- **WHEN** `--check` runs after a completed apply
- **THEN** every agent is reported present and the command is reported at its path

#### Scenario: A check with the command missing

- **WHEN** `symphron` is not on `PATH`
- **THEN** the check reports it missing and names the fix, and still changes nothing
