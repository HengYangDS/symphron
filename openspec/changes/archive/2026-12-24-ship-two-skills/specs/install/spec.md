## ADDED Requirements

### Requirement: The install ships the two skills with the command

`symphron install` SHALL write the two skills, `symphron-record` and `symphron-closeout`, for each
agent whose configuration exists, as `<name>/SKILL.md` under that agent's skills folder
(`.claude/skills`, `.codex/skills`, `.hermes/skills` in the person's home), holding the exact text
of the running command's package, and SHALL write nothing for an absent agent.

#### Scenario: A plan over a machine with two agents

- **WHEN** the command runs with no operation and two agents' configurations exist
- **THEN** the plan reports each of the two agents' skills as `would write` and the absent agent's
  as none, and writes nothing

#### Scenario: An apply writes the packaged text

- **WHEN** the command runs with `--apply`
- **THEN** each present agent's skills folder holds both `SKILL.md` files, each equal to the
  package's text, and the run records them

### Requirement: A changed skill is replaced and restored

An installed skill whose text differs from the package's SHALL be reported and replaced on apply
with the run's backup; the uninstall SHALL restore the bytes that were there before, or remove
the file and its skill folder when the run created them and nothing else is in the folder.

#### Scenario: A skill from another version

- **WHEN** an installed skill's text differs from the package's
- **THEN** the plan reports `would replace`, the apply replaces it keeping a backup, and the
  uninstall restores the earlier text

#### Scenario: An uninstall removes what it created

- **WHEN** the run created the skill folder and the uninstall runs
- **THEN** the skill files and the empty skill folders are removed and the run is released

#### Scenario: A skill the person edited after the installation

- **WHEN** a skill the run created holds other text at the uninstall
- **THEN** the uninstall reports it `mismatch` and keeps the file

### Requirement: The check compares each installed skill with the command

`symphron install --check` SHALL report, for each present agent and each skill, `matching` when
the installed text equals the package's, `different` when it does not, `absent` when the file
is missing, and `unreadable` when the file cannot be read, naming the file, and SHALL report an
installation whose skills are not all matching as waiting.

#### Scenario: A check after an installation

- **WHEN** the command runs with `--check` after an apply
- **THEN** each present agent's two skills are reported `matching` with their files named

#### Scenario: A skill edited after the installation

- **WHEN** an installed skill's text differs from the package's
- **THEN** the check reports it `different` with its file named and the installation as waiting
