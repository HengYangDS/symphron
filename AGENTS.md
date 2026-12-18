# symphron

Entry point for every agent working in this repository.

Use the installed ETHOS product. Run `ethos status --json` in the target worktree and follow its current result; the version-matched guidance it reports under `governance_context.agent_guidance.path` is the operating contract. OpenSpec owns accepted Change intent and its task progress. Before changing tracked files, obtain a passing current `ethos lane prewrite` decision for the exact root and paths. This file grants no mutation authority, and no host state, projection or visible Work Lane does.

## What this is

A small library and command that keeps a person's own words, an agent's marked readings of them, and the state of agreement between the two, for one person working with several coding agents. `openspec/specs/` states the accepted behavior; `openspec/changes/` holds work in progress.

## Rules

- No real person's words, session records, names or local paths enter this repository, in source, fixtures, examples or commit messages. Fixtures are invented.
- What a record format means is data, not code: per-agent criteria live in `src/symphron/criteria/` and carry the client versions they were checked against.
- A record whose origin cannot be shown is never recorded as the person's own words. Unknown structure stops the run with an error; it is never guessed or skipped silently.
- Standard library only until a change states why a dependency is needed. Python 3.14 is the floor, and 3.15 is not supported.
- Write the failing test first. Tests use `unittest` and invented fixtures.
- Code, comments, command output and documents are in English; the guides and case under `docs/zh/` are the standing Chinese exception.

## Commands

- Tests: `PYTHONPATH=src python3.14 -m unittest discover -s tests`
- Specification check: `openspec validate --all --strict`
- Before a full proof, on a committed head: `ethos prove --readiness --execute --root <worktree>` runs every gate but the tests in seconds, and `ethos status` reports a gap in the repository paradigm, which the readiness run does not check; queue the proof's ticket only once both pass.
- After a landing that changes `src/`: on a clean tree (`git status --porcelain` empty), run `uv tool install --force <checkout>` from the declared checkout, then compare the installed `symphron` package under `uv tool dir` with `git archive <landed head> src/symphron`, `__pycache__` aside. To check a worktree or a release tag without changing the host's declared install, set both `UV_TOOL_DIR` and `UV_TOOL_BIN_DIR` to temporary directories for that check.
