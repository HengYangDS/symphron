# symphron

Entry point for every agent working in this repository.

## What this is

A small library and command that keeps a person's own words, an agent's marked readings of them, and the state of agreement between the two, for one person working with several coding agents. `openspec/specs/` states the accepted behavior; `openspec/changes/` holds work in progress.

## Rules

- No real person's words, session records, names or local paths enter this repository, in source, fixtures, examples or commit messages. Fixtures are invented.
- What a record format means is data, not code: per-agent criteria live in `src/symphron/criteria/` and carry the client versions they were checked against.
- A record whose origin cannot be shown is never recorded as the person's own words. Unknown structure stops the run with an error; it is never guessed or skipped silently.
- Standard library only until a change states why a dependency is needed. Python 3.14 is the floor, and 3.15 is not supported.
- Write the failing test first. Tests use `unittest` and invented fixtures.
- Code, comments, command output and documents are in English.

## Commands

- Tests: `PYTHONPATH=src python3.14 -m unittest discover -s tests`
- Specification check: `openspec validate --all --strict`
