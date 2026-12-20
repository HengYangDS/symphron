## ADDED Requirements

### Requirement: An item states where it applies

An item version MAY state `applies`, a non-empty list of path patterns naming directories or
files; an item version without it applies everywhere. A relative pattern SHALL resolve against
the record's repository root (the nearest ancestor of the body holding `.git`, else the body's
directory); an absolute pattern SHALL stand as written. A pattern SHALL be normalized before it is
stored or compared: `.` and `..` resolved, trailing slash dropped, symbolic links and letter case
resolved.

#### Scenario: An item added with patterns

- **WHEN** `item add` is given `--applies src --applies docs`
- **THEN** the item's version states `applies` as `src` and `docs`, and the generated body shows `- Applies to: src, docs`

#### Scenario: Patterns are normalized

- **WHEN** a pattern is given as `./src/` or as a path holding `..`
- **THEN** the stored pattern has `.` and `..` resolved and no trailing slash

#### Scenario: A relative pattern

- **WHEN** an item states a relative pattern and the record's body lies inside a repository
- **THEN** the pattern resolves against that repository's root

#### Scenario: A malformed applicability in the ledger

- **WHEN** an item entry states `applies` as something other than a non-empty list of valid patterns
- **THEN** loading the items ledger stops with an item fault naming the item

### Requirement: The item commands write where an item applies

`symphron item add` and `item change` SHALL accept `--applies PATTERN` repeated, setting or
replacing the list, and `--everywhere`, clearing it; giving both or no change SHALL be refused. A
pattern that is empty, holds a comma or a line break, or starts with `~` SHALL be refused without
writing. The generated body SHALL show `- Applies to: PATTERN, PATTERN`; split children SHALL
inherit it; import SHALL read that line back into `applies`.

#### Scenario: A pattern the ledger refuses

- **WHEN** a pattern is empty, holds a comma or a line break, or starts with `~`
- **THEN** the command refuses naming the pattern, and writes nothing

#### Scenario: Applicability given as a field

- **WHEN** `item add` or `item change` is given `--field Applies to=src`
- **THEN** the command refuses and names `--applies`

#### Scenario: Changing and clearing applicability

- **WHEN** `item change` is given `--applies docs`, and later `--everywhere`
- **THEN** the first version states only `docs`, the second has no `applies`, and each is a new version

#### Scenario: Both flags together

- **WHEN** `item change` is given both `--applies src` and `--everywhere`
- **THEN** the command refuses and writes nothing

#### Scenario: Another field changes

- **WHEN** `item change` changes the level of an item that states `applies`
- **THEN** the new version keeps the same `applies`

#### Scenario: A split item

- **WHEN** an item that states `applies` is split
- **THEN** each child version states the same `applies`

#### Scenario: Importing a body

- **WHEN** a body whose item shows `- Applies to: src, docs` is imported
- **THEN** the imported item version states `applies` as `src` and `docs` and its fields hold no `Applies to`

### Requirement: The item list command lists where each item applies

`symphron item list --record NAME` SHALL print one line per item in ledger order, giving its id,
level, state and applicability: `everywhere`, or the patterns joined by `, `.

#### Scenario: Items with and without applicability

- **WHEN** `item list` runs on a record whose items include one that states `applies` and one that does not
- **THEN** the first line names the patterns and the second says `everywhere`

### Requirement: The projection selects items by their applicability

The projection SHALL include only the items in force that apply everywhere, whose pattern covers
the session's directory, or whose pattern meets a path named in the prompt. A pattern covers a
path when they are equal or the path lies under the pattern's directory, and meets a prompt path
when either covers the other. Selection SHALL depend only on applicability, directory and prompt;
with neither a directory nor a prompt, every item SHALL be selected.

#### Scenario: An item that applies everywhere

- **WHEN** a projection is made for any directory and prompt
- **THEN** an item without `applies` is shown

#### Scenario: A pattern covering the session's directory

- **WHEN** an item states `applies` as `src` and the session's directory lies under the record's repository root joined with `src`
- **THEN** the item is shown

#### Scenario: A pattern not covering the session's directory

- **WHEN** an item states `applies` as `src` and the session's directory lies under `docs`
- **THEN** the item is not shown, and the header names one item not selected with `symphron item list --record NAME`

#### Scenario: A path named in the prompt

- **WHEN** the prompt names `src/app.py`, or `` `src/app.py`. ``, and an item states `applies` as `src/app.py` or as `src`
- **THEN** the item is shown

#### Scenario: A prompt naming a directory

- **WHEN** the prompt names `./src` and an item states `applies` as `src/app.py`
- **THEN** the item is shown

#### Scenario: No directory and no prompt

- **WHEN** a projection is made with neither a session directory nor a prompt text
- **THEN** every item in force is selected and no not-selected line appears

### Requirement: A prompt path is read from the prompt's tokens

Paths named in the prompt SHALL be the whitespace- or punctuation-delimited tokens that hold `/`
and no `://`, with trailing sentence punctuation dropped. A relative path SHALL resolve against the
session's directory; a token without `/` SHALL NOT be taken as a path.

#### Scenario: A token that is not a path

- **WHEN** the prompt holds a bare file name with no `/`
- **THEN** it is not taken as a path named in the prompt

#### Scenario: A relative path in the prompt

- **WHEN** the prompt names `../docs/a.md` and the session's directory is the repository root joined with `src`
- **THEN** it is resolved to the repository root joined with `docs/a.md` before it is matched

#### Scenario: Punctuation around a path

- **WHEN** the prompt names a path inside backticks or followed by a comma or a full stop
- **THEN** the punctuation is dropped and the path itself is matched

### Requirement: The projection names the items it did not select

Items not selected SHALL NOT be shown. When any item is not selected, the projection SHALL state
their count on one line of its header naming `symphron item list --record NAME`, and the budget
rules SHALL apply to the selected items only.

#### Scenario: The not-selected line

- **WHEN** two items in force are not selected
- **THEN** the header states `2` items not selected and names `symphron item list --record NAME`

#### Scenario: The budget applies to the selected items

- **WHEN** the items not selected would have pushed the projection over its budget
- **THEN** only the selected items count against the budget, and nothing is shortened or cut for the unselected ones
