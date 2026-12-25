## MODIFIED Requirements

### Requirement: A prompt path is read from the prompt's tokens

Paths named in the prompt SHALL be the whitespace- or punctuation-delimited tokens that hold `/`
and no `://`, with surrounding punctuation dropped. A token SHALL lose a trailing line number and
column number, each written as a colon and digits, before it is resolved as a path. A relative path
SHALL resolve against the session's directory; a token without `/` SHALL NOT be taken as a path,
and neither SHALL a token resolving to the filesystem root or to a directory above the session's
own.

#### Scenario: A token that is not a path

- **WHEN** the prompt holds a bare file name with no `/`
- **THEN** it is not taken as a path named in the prompt

#### Scenario: A lone slash

- **WHEN** the prompt holds `/` as a token
- **THEN** it is not taken as a path named in the prompt

#### Scenario: A directory above the session's own

- **WHEN** a session works in one project and the prompt names the directory that holds all projects
- **THEN** the items of the other projects are not selected

#### Scenario: A relative path in the prompt

- **WHEN** the prompt names `../docs/a.md` and the session's directory is the repository root joined with `src`
- **THEN** it is resolved to the repository root joined with `docs/a.md` before it is matched

#### Scenario: Punctuation around a path

- **WHEN** the prompt names a path inside backticks or bold, or followed by a comma or a full stop
- **THEN** the punctuation is dropped and the path itself is matched

#### Scenario: A path with a line number

- **WHEN** the prompt names `src/app.py:42` or `src/app.py:42:7`, and an item states `applies` as
  `src/app.py` or as `src`
- **THEN** the item is shown, as it is when the prompt names `src/app.py`
