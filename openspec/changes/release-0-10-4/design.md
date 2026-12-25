## Context

`VERSION` is the one place the version is written. `main` follows `dev`, and a release creates the
version's tag on the accepted head without moving a branch. A tag once pushed is final.

## Goals / Non-Goals

**Goals:** a tag that holds the two Changes, with notes that say what a person notices after
upgrading.

**Non-Goals:** any change to the package's code or tests.

## Decisions

- **`0.10.4`, a patch version.** One Change makes the installer refuse a hook entry without a
  string `command` and has both guides state the `:line` suffix removed from a prompt path; one
  raises the two Codex trust timing tests' mocked deadline. No command is removed and no setting
  changes meaning.
- **Tag at the landing.** ETHOS tags the landed head alone; `0.9.0` was not tagged before the next
  version landed and could not be released afterwards.
- **`trust-timing` is not named in the notes.** It changes only tests; a reader of the changelog
  acts on behaviour.

## Risks / Trade-offs

- A tag cannot be moved or deleted on GitHub, so a mistake in the release needs a new version.
