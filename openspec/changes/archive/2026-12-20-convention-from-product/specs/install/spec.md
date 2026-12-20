## ADDED Requirements

### Requirement: The convention for agents is generated from the conventions

Symphron SHALL generate the convention for agents from `conventions.toml`: the restatement phrases, the marker forms an agent writes in a question, and the answers that confirm, reject, skip or approve a reading. `symphron convention` SHALL print that text and change nothing.

#### Scenario: The printed convention

- **WHEN** `symphron convention` runs
- **THEN** it prints the generated convention, holding every restatement phrase, marker form and answer list the conventions data gives, and no file changes

#### Scenario: A value in the conventions data changes

- **WHEN** a restatement phrase, marker form or answer list in the conventions data changes
- **THEN** the printed convention and the block an apply writes show the changed value, with no other edit

## MODIFIED Requirements

### Requirement: The reply form lands as one marked block from the person's file

With `--reply-form PATH` an apply SHALL write the file's text followed by the convention generated from the conventions, separated by a blank line, as one block between Symphron's markers into each carrier that holds text blocks, and SHALL carry no copy of that text itself.

#### Scenario: A block is written

- **WHEN** the apply runs with `--reply-form` and a carrier's file exists
- **THEN** the file holds the person's reply form, then a blank line, then the generated convention between the markers, and the rest of the file is unchanged

#### Scenario: No reply-form file is named

- **WHEN** the command runs without `--reply-form`
- **THEN** no block is written, removed or read

### Requirement: The reply form is compared with its source

With `--reply-form PATH` and a completed apply, `--check` SHALL compare each carrier's block with the person's reply form followed by the convention generated from the conventions, and with `--output-style PATH` SHALL compare that file with the same text. A difference or an absent block SHALL be reported with the file and both hashes. A carrier the check cannot read SHALL be reported as not verified, naming the file to compare by hand.

#### Scenario: A block that matches its source

- **WHEN** the check runs after an apply with `--reply-form` and the block is unchanged
- **THEN** each carrier holding the block is reported as matching

#### Scenario: The source changed after the apply

- **WHEN** the reply-form file's text differs from the text the block was written from
- **THEN** the check reports the carrier and both hashes, and changes neither file

#### Scenario: A block that lacks the convention

- **WHEN** a carrier's block holds only the person's reply form and not the generated convention
- **THEN** the check reports the carrier as different from its source

#### Scenario: An output style named

- **WHEN** `--check --output-style PATH` runs and the file holds the person's reply form followed by the generated convention
- **THEN** it is reported as matching, and a difference is reported the same way

#### Scenario: A carrier that cannot be verified

- **WHEN** no output style is named and Claude Code's carrier is the person's own output style
- **THEN** the check reports it as not verified and names the file to compare by hand
