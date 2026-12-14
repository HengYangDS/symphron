## Context

`VERSION` holds `0.4.0`; `pyproject.toml` has `version = "0.4.0"`; `uv.lock` records `version = "0.4.0"` for the editable project. ETHOS reads the release version from the paradigm's version file (`VERSION`), `pyproject.toml` and `package.json`, and refuses a release when they disagree (`committed_release_version` in ETHOS's `adapters/repo/release.py`). It refuses one form outright: a `pyproject.toml` that both states `version` and lists it in `dynamic` (`release_version_source_dynamic`). A `pyproject.toml` with no `version` and `dynamic = ["version"]` contributes nothing, so `VERSION` alone names the release; ETHOS's own repository is written that way.

## Goals / Non-Goals

**Goals:**

- The version is written once, in `VERSION`; the package metadata and the lockfile follow from it.
- A release changes `VERSION` and `CHANGELOG.md` only.

**Non-Goals:**

- Changing the version or making a release: the built package stays `0.4.0`.
- Deriving the version from Git tags (`hatch-vcs`): the tag is made from `VERSION` by `ethos land --release`, so the tag follows the file, not the other way round, and a build from a tree without tags would have no version.

## Decisions

### 1. hatchling's regex version source reads `VERSION`

`[tool.hatch.version]` sets `path = "VERSION"` and `pattern = "^(?P<version>\S+)$"`. The default pattern looks for an assignment such as `__version__ = "…"`, which a plain file does not hold. hatchling 1.33.0 applies the pattern with `re.search(pattern, contents, flags=re.MULTILINE)`, so the pattern matches the file's one line without its newline. No plugin is added: the regex source ships with hatchling, the build backend the project already declares.

### 2. The lockfile records the project's version as dynamic

After the change `uv lock --offline` rewrites only the project's entry: its `version` line goes, and uv reports `Updated symphron v0.4.0 -> (dynamic)`. In a temporary copy, `VERSION` set to `9.9.9` left `uv lock --check --offline` passing and `uv build --wheel --offline` produced `symphron-9.9.9-py3-none-any.whl`, so a release needs no new lock and the wheel names what `VERSION` holds.

### 3. The test checks the declaration, not a build

The new test reads `pyproject.toml` and asserts no `version`, `version` in `dynamic`, and `path = "VERSION"`; it then applies the declared pattern to `VERSION` the way hatchling does and expects the file's version. Building a wheel inside the suite would need the build backend and a network or a filled cache; the behaviour gate's `uv sync --locked --offline` already builds the editable package from this declaration, and `symphron --version` reads the version from that build's metadata.

### 4. The missing changelog entry of `status-in-local-time`

That Change landed on `dev` without a line under `[Unreleased]`. This Change adds it with its own, so that the next release's section names both.

## Risks / Trade-offs

- An editable environment synced before a version change keeps the old metadata until it is synced again, as it did with a static version.
- A tool that reads `project.version` from `pyproject.toml` directly finds none. Nothing in the repository or in ETHOS does; ETHOS reads `VERSION`.
- The pattern accepts a `VERSION` that is not in its canonical form: without the final newline, or with a second line, hatchling still builds. ETHOS reads the file as exactly the version and one newline and refuses a release otherwise, and the test now holds the file to that form, so a damaged file fails the suite before it reaches a release.

## Independent review of this Change (12-14)

A reviewer that had not seen the change built wheels from a copy, installed one into a fresh environment (`symphron --version` printed `symphron 0.4.0`), set `VERSION` to `9.9.9` and got a `9.9.9` wheel with `uv lock --check` still passing under the pinned uv, and read ETHOS's version reading; it found nothing blocking. Its findings and their answers:

- The pattern does not refuse a `VERSION` with a missing newline or a second line: answered in the risk above; the guard is ETHOS's canonical form, which the test now asserts.
- The test compared the matched version with the stripped file, so the suite would pass on a file ETHOS refuses: it now requires the file to be the version and one newline.
- No test builds a wheel: kept, for the reason in Decision 3; the reviewer's build is this Change's evidence that the metadata follows `VERSION`.
- The main spec still names `pyproject.toml` and `uv.lock` until the Change is archived: the archive replaces it, after the proof (task 2.2).
