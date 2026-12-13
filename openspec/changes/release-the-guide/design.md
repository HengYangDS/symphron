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
- The tag is created by `ethos land --release` from `VERSION`. Nothing in this repository makes `pyproject.toml`, `uv.lock` and `CHANGELOG.md` agree with it; they are kept equal by the release Change, as for every earlier release.
- In an editable environment (`uv sync`), the metadata is written at sync time; after `pyproject.toml` changes, `--version` reports the old version until the environment syncs again.

## Independent review of this Change (12-14)

A reviewer that had not seen the Change read commits `81c53f6` and `10a3387`, built a wheel from the worktree into a fresh environment (`symphron --version` printed `symphron 0.4.0`), and ran the suite on a copy (629 tests pass). It found nothing blocking. Its four minor findings and their answers:

1. The usage message did not name `--version`, so a person who typed `-V` was not pointed to it. Answered: the usage names `symphron --version`, with a test. `-V` is not added; nothing asks for a second spelling.
2. An editable environment reports the version it was synced with. Answered: stated under Risks above.
3. No test ties the installed metadata to `VERSION`, `pyproject.toml` and `uv.lock`. Not added: such a test compares carriers after the fact and makes none of them the source. The fix that removes the comparison is for `pyproject.toml` to take its version from `VERSION` through hatchling's dynamic version, which also changes what `uv.lock` records and the publication requirement's list of carriers; it is left to its own Change.
4. The English guide line began with "Then" after a sentence about uv. Answered: it now reads "Once it is installed, …".
