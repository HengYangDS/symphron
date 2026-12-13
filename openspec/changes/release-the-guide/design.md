## Context

The release follows the same path as `0.2.0` and `0.3.0`: one Change moves the version and the changelog together, `ethos land --release` names the tag from the committed version, and `ethos publish` sends `dev`, `main` and the tag to both peers. The one addition is the version flag, which the release needs so that a person can check what the guide's install line gave them.

## Goals / Non-Goals

**Goals:**

- A tag that holds the guide, so that the guide's install line installs a release that documents itself.
- A way for the person who ran that line to see which release they have.

**Non-Goals:**

- No change to what the hooks deliver, to the record grammar or to the supported Python.
- No new place that states the version.

## Decisions

1. **The flag reads the installed package's metadata.** `importlib.metadata.version("symphron")` returns the version the wheel was built with, which comes from `pyproject.toml`. The alternatives each add a carrier of the version that must be kept equal to the others: a `__version__` constant in the package, or reading `VERSION`, which is not in the wheel. The publication requirement already names four carriers (`VERSION`, `pyproject.toml`, `uv.lock`, `CHANGELOG.md`); this design adds none.
2. **A source tree that is not installed says so.** Without metadata there is no version to report, and guessing one from a file nearby could report a version that is not the one running. The flag prints that the version is unknown and why, and exits 1, so a script can tell the two cases apart.
3. **The version is `0.4.0`.** Since `0.3.0` the Changes added behaviour (new commands, record scopes, conversations, the guide, the flag), changed output wording, and fixed faults; none removed a command or narrowed the supported Python. Under Semantic Versioning that is a minor release.
4. **One Change carries the flag and the release.** The flag exists to make the release's install line checkable; landing it in its own Change would add a proof and a landing for nothing the release does not need at the same time.
5. **The changelog format stays as it is.** The latest tag of Keep a Changelog is `v1.1.2` (read on 2026-12-14); the file already follows that format.

## Risks / Trade-offs

- An install from a local path without a build (for example `PYTHONPATH=src`) reports the version as unknown. Developers who run the command from the tree get exit 1 from `--version` and every other command still works.
- The tag is created by `ethos land --release` from `VERSION`; a mismatch among the four carriers would stop the release before the tag, which is the intended guard.
