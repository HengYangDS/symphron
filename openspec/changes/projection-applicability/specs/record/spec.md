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
and no `://`, with surrounding punctuation dropped. A relative path SHALL resolve against the
session's directory; a token without `/` SHALL NOT be taken as a path, and neither SHALL a token
resolving to the filesystem root.

#### Scenario: A token that is not a path

- **WHEN** the prompt holds a bare file name with no `/`
- **THEN** it is not taken as a path named in the prompt

#### Scenario: A lone slash

- **WHEN** the prompt holds `/` as a token
- **THEN** it is not taken as a path named in the prompt

#### Scenario: A relative path in the prompt

- **WHEN** the prompt names `../docs/a.md` and the session's directory is the repository root joined with `src`
- **THEN** it is resolved to the repository root joined with `docs/a.md` before it is matched

#### Scenario: Punctuation around a path

- **WHEN** the prompt names a path inside backticks or bold, or followed by a comma or a full stop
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

## MODIFIED Requirements

### Requirement: Items are kept in an items ledger by version

Each record SHALL keep `items.jsonl` beside its ledgers, one entry per item version. An entry SHALL
hold the item's identifier, version, level, state, every field except `Reading`, the action
(`create`, `change`, `state`, `withdraw`, `split`), its UTC time and writer, and MAY state
`applies`, a list of patterns. The latest version SHALL be in force and earlier versions SHALL stay;
versions start at 1 and increase by one. Another kind of entry is skipped; a malformed item entry
stops the read.

#### Scenario: A new item

- **WHEN** an item is added
- **THEN** the ledger holds version 1 with action `create`, its level and state, its fields, its
  UTC time and its writer

#### Scenario: An item that states where it applies

- **WHEN** an item version states `applies`
- **THEN** the entry holds the patterns and the generated body shows `- Applies to:` with them

#### Scenario: A later version of an item

- **WHEN** an item's state, level or fields change
- **THEN** the ledger holds the next version of that identifier, the version is in force, and the
  earlier version stays

#### Scenario: A version written twice

- **WHEN** an append would write an identifier and version already in the ledger
- **THEN** it is refused and no line is written

#### Scenario: An entry the reader cannot read

- **WHEN** the ledger holds an item entry lacking its identifier, version, level, state, fields,
  action, time or writer, or holding one of the wrong type
- **THEN** reading stops with an error naming the entry

### Requirement: Item commands validate before appending

`symphron item` SHALL provide `add`, `change`, `read`, `state`, `withdraw`, `split` and `list`.
Each command SHALL require a declared record in force and SHALL validate the whole change before
writing; a refusal names the offending value and writes nothing. A new identifier SHALL match
the marker pattern and SHALL be unused. A projected result SHALL state its level's required
fields, checked at write time.

#### Scenario: Adding an item

- **WHEN** `item add` names a new identifier, a level and a state the conventions know, fields and
  a reading
- **THEN** version 1 is appended and the reading is stored as the next reading version

#### Scenario: Adding an item without an identifier or level the conventions know

- **WHEN** `item add` names an identifier the marker cannot name, a level or state outside the
  conventions, or an identifier already written
- **THEN** it is refused naming the value and no line is written

#### Scenario: An item missing a field its level requires

- **WHEN** `item add` or `item change` would leave a projected item without a field its level
  requires, or with a Plan the status rule reports
- **THEN** it is refused naming the defect and no line is written

#### Scenario: Changing a field or level

- **WHEN** `item change` gives a different level or a different value for a stored field
- **THEN** the next version holds the change and the earlier version stays

#### Scenario: Changing the reading

- **WHEN** `item read` gives a non-empty text different from the latest reading version
- **THEN** the next reading version is appended and the item record is not changed

#### Scenario: A reading unchanged

- **WHEN** `item read` gives the text of the latest reading version
- **THEN** it is refused as unchanged and no version is appended

#### Scenario: Changing the state

- **WHEN** `item state` gives a state the conventions know other than `withdrawn`, and a different
  state from the current one
- **THEN** the next item version holds the new state

#### Scenario: Withdrawing an item

- **WHEN** `item withdraw` names an item not already withdrawn
- **THEN** the next item version holds state `withdrawn` with action `withdraw`

#### Scenario: Splitting an item

- **WHEN** `item split` names an item not withdrawn or replaced and two or more new identifiers
- **THEN** one append writes version 1 of each new item with the old item's level, state and
  fields except `Reading`, and the old item's next version with state `replaced`, all with action
  `split`

#### Scenario: Listing items

- **WHEN** `item list --record NAME` runs
- **THEN** it prints one line per item in ledger order with its identifier, level, state and
  applicability

#### Scenario: The writer of an item change

- **WHEN** an item command has both `--agent` and `--session`, neither, or only one
- **THEN** it records `{"agent", "session"}, records `{"person": true}`, or is refused

#### Scenario: Referring to an item that does not exist

- **WHEN** `item change`, `read`, `state`, `withdraw` or `split` names an identifier no version
  holds
- **THEN** it is refused naming the identifier and no line is written
