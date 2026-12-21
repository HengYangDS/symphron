# screen Specification

## Purpose

How every symphron command presents its result: a human frame for a person at a terminal and a
JSON document for a program, derived from one result value; how a refusal is stated; how the hook
commands write the client protocol; and how diagnostics are logged.

## ADDED Requirements

### Requirement: Every command result has a human frame and a JSON document

Every command that reports a result (`install`, `record`, `destination`, `item`) SHALL derive a
human frame and a JSON document from one result value: by default it writes the frame to standard
output, and with `--json` the document and nothing else there. `--version` and `convention` keep
their text output and with `--json` write a document carrying the same fact. Both renderings
carry the same facts and the same exit status.

#### Scenario: A command without `--json` writes a human frame

- **WHEN** `symphron install --check` runs without `--json`
- **THEN** standard output holds one human frame whose first line names `symphron install` and its
  state, and standard output holds no JSON document

#### Scenario: A command with `--json` writes one document

- **WHEN** the same command runs with `--json`
- **THEN** standard output parses as exactly one JSON object and nothing else, carrying the same
  facts as the frame

#### Scenario: The exit status agrees in both renderings

- **WHEN** a command is refused with and without `--json`
- **THEN** the exit status is the same non-zero value in both renderings

#### Scenario: Version and convention keep their text and gain a document

- **WHEN** `symphron --version` or `symphron convention` runs with and without `--json`
- **THEN** without `--json` standard output is the version line or the convention text, and with
  `--json` it is one JSON object carrying `version` or `text`

### Requirement: The JSON document opens with its version and outcome

The JSON document SHALL be one JSON object indented by two spaces, keys in declared order, ending
with one trailing newline. Its first four keys SHALL be `schema_version` (integer), `ok` (boolean),
`state` (`ok`, `waiting` or `refused`) and `command` (string), in that order; `ok` is true unless
`state` is `refused`. A command's keys SHALL NOT repeat a header key or `problem`. A refusal SHALL
carry a `problem` object with `title`, `evidence`, `impact` and `fix`.

#### Scenario: A successful document opens with the header

- **WHEN** any command runs with `--json` and succeeds
- **THEN** the object's first four keys are `schema_version`, `ok` true, `state` `ok` and
  `command`, in that order, followed by the command's own keys in declared order, with non-ASCII
  text as UTF-8 characters and one trailing newline

#### Scenario: A waiting document carries its state and still succeeds

- **WHEN** a command runs with `--json` and waits on a person, such as an install plan
- **THEN** the object has `ok` true and `state` `waiting`, and the exit status is 0

#### Scenario: The document header keys are reserved

- **WHEN** a command's own keys include `schema_version`, `ok`, `state`, `command` or `problem`
- **THEN** building the document raises `ValueError` instead of letting the command key replace
  the header

#### Scenario: A refusal is a document with a problem

- **WHEN** a command is refused with `--json`
- **THEN** standard output holds one object with `ok` false, `state` `refused` and a `problem`
  whose keys `title`, `evidence`, `impact` and `fix` are strings in that order, `title`, `impact`
  and `fix` non-empty, standard error is empty, and the exit status is non-zero

### Requirement: The human frame names the command and state first

The first line of the human frame SHALL be `<command>: <state>`, where state is `ok` (the
command did what was asked), `waiting` (the result waits on a person) or `refused` (it did not).
After it SHALL come reason lines, then labelled fields in one label column, then the next command
or the fix. A refusal SHALL state one problem: its title, then `evidence`, `impact` and `fix`.

#### Scenario: A plan waits for a person

- **WHEN** `symphron install` runs without `--apply`
- **THEN** the first line is `symphron install: waiting` and a `next` field names
  `symphron install --apply`

#### Scenario: A refusal states its problem

- **WHEN** a command is refused without `--json`
- **THEN** standard output's first line ends with `: refused`, the problem's title appears as a
  reason line, and `evidence`, `impact` and `fix` appear as labelled fields

#### Scenario: A completed command says so

- **WHEN** a command completes what was asked
- **THEN** the first line ends with `: ok`

### Requirement: Fields align in one column and wrap by display width

Labelled fields SHALL align their values in one column, two spaces after the widest label. On a
terminal, values SHALL wrap to the display width (terminal size, then `COLUMNS`, then 80 columns;
East Asian wide characters count as two cells), continuation lines aligned to the value column;
with fewer than 20 cells for values, each label SHALL sit above its value. Non-terminal output
SHALL carry no ANSI escape and SHALL NOT be wrapped or cut.

#### Scenario: Wide characters are counted as two cells

- **WHEN** a value contains East Asian wide characters and standard output is an 80-column
  terminal
- **THEN** every rendered line measures at most 80 cells, counting each wide character as two

#### Scenario: Piped output is unchanged by width

- **WHEN** the same command's standard output is a pipe
- **THEN** no ANSI escape appears and no line is wrapped or cut

#### Scenario: A narrow terminal stacks label and value

- **WHEN** standard output is a terminal too narrow to leave 20 cells for values
- **THEN** each label sits on its own line above its value

### Requirement: Colour only on a colour-capable terminal

The human frame SHALL write colour only when the stream is a terminal, `NO_COLOR` is unset and
`TERM` is not `dumb`.

#### Scenario: A pipe carries no colour

- **WHEN** the frame is written to a pipe
- **THEN** no ANSI escape appears

#### Scenario: `NO_COLOR` or a dumb terminal removes colour

- **WHEN** the stream is a terminal and either `NO_COLOR` is set or `TERM` is `dumb`
- **THEN** no ANSI escape appears

### Requirement: Diagnostics are structured logs on standard error

Diagnostics that are not a result SHALL go to standard error through Python's `logging`,
configured once in the presentation module: human-readable on a terminal, one JSON object per line
otherwise, with `LOG_FORMAT` (`human` or `json`) overriding and other values ignored. Levels SHALL
be error, warn, info and debug, info by default and debug set by the caller. Records SHALL carry
structured attributes, never a secret value, and a result SHALL never be logged.

#### Scenario: A pipe gets JSON lines

- **WHEN** a record is written while standard error is a pipe
- **THEN** standard error holds one JSON object on one line with the level, logger, message and
  the record's attributes

#### Scenario: A terminal gets a readable record

- **WHEN** a record is written while standard error is a terminal
- **THEN** standard error holds one human-readable line

#### Scenario: `LOG_FORMAT` overrides the stream

- **WHEN** `LOG_FORMAT` is `human` with standard error a pipe, or `json` with standard error a
  terminal
- **THEN** the record uses the named form; any other `LOG_FORMAT` value leaves the stream to
  decide

#### Scenario: Configuring twice keeps one handler

- **WHEN** the logger is configured more than once
- **THEN** one handler is attached to the logger and a record is written once

### Requirement: The hook commands write the client protocol object

`symphron hook claude-code`, `codex` and `hermes` SHALL write the client's own protocol object to
standard output through the presentation module, indented by two spaces with one trailing newline,
and SHALL NOT add `schema_version` or `ok`. They SHALL write nothing when there is nothing to
deliver and SHALL always exit 0.

#### Scenario: A hook delivers a projection

- **WHEN** a hook has a projection to deliver
- **THEN** standard output is one JSON object with `context` for Hermes or
  `hookSpecificOutput.additionalContext` for Claude Code and Codex, and no `schema_version` or
  `ok` key

#### Scenario: A failing hook still answers the client

- **WHEN** hook handling fails
- **THEN** standard output holds the client-shaped context message and the exit status is 0

#### Scenario: A hook with nothing to say is silent

- **WHEN** a hook has no projection to deliver
- **THEN** standard output is empty and the exit status is 0

### Requirement: Only the screen package writes the screen

Screen output and logs SHALL be written only by the `screen` capability package; every other
module SHALL hand it a result value.

#### Scenario: Another module writes the screen directly

- **WHEN** the suite runs after a module under `src/symphron/` outside `screen/` calls `print`,
  `sys.stdout.write` or `sys.stderr.write`
- **THEN** the shape test fails and names the module and the line
