## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: The check names another tool's entry without printing a value

`--check` SHALL name another tool's entry by the program it runs, read with the shell's quoting
rules, and SHALL never print a value from its command; an entry that names no program SHALL be
named by the variable name before `=` of its first word when that is a name, or by `a command`.

#### Scenario: Another tool's entry sets a variable before its command

- **WHEN** another tool's entry begins with `NAME=value` and no program in the line can be named,
  or the value holds a secret
- **THEN** the check names the entry by `NAME`, and prints neither the value nor any other part
  of the line as the name

#### Scenario: Another tool's entry quotes a path with spaces

- **WHEN** another tool's entry runs a quoted program path whose directory holds a space
- **THEN** the check names the entry by the program's last path segment
