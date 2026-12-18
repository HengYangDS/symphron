# Design

## Context

`mise run check` runs `uv lock --check`, the suite and `openspec validate --all --strict`.
The repository's mise toolchain is its one toolchain owner (`.config/mise/config.toml`),
and `openspec` is not in it today. OpenSpec publishes standalone release binaries
(`openspec-<os>-<arch>.tar.gz`) for the three platforms the lock declares
(`linux-arm64`, `linux-x64`, `macos-arm64`), so mise's `github:` backend can install it
without adding Node to the toolchain; the npm package needs Node >= 22.20.

## Goals / Non-Goals

**Goals:**

- `mise lock` records `openspec` for exactly the three declared platforms.
- Every documentation index names the judge-proposals section the guides carry.
- The task rules state the pre-archive format check.
- Both guides state the supported platforms.
- `AGENTS.md` states how to verify an installed package without changing the declared
  tool install.

**Non-Goals:**

- No change to any source file, specification, ledger or package metadata.
- No change to the `check` or `fix` tasks themselves.
- No change to the Homebrew installation on this host.

## Decisions

- **Pin `openspec` through `github:Fission-AI/OpenSpec = "2.4.1"`.** The GitHub release
  carries standalone binaries for the three locked platforms; the npm package would pull
  Node into the toolchain. The version matches the `openspec` this host runs today
  (2.4.1).
- **Judge-proposals mention.** `README.md` adds "reading proposals from a judge sidecar"
  to the guide's list of topics; each docs index adds the same topic in its own language.
  The section heading is the anchor the guide already has.
- **Format-check rule.** One sentence in `openspec/config.yaml` `rules.tasks`: the
  repository's format check runs on changed files before the archive commit; the proof's
  `source-format` gate runs after the archive and a drift forces a compensate cycle.
- **Platform boundary.** Each guide's Install section states that Symphron supports macOS
  (Apple silicon) and Linux (x64 and arm64), and other platforms are not supported. The
  list matches the toolchain spec's declared platforms; the guide is the reader-facing
  boundary the plan's terminal state asks for.
- **Install-verification line.** `AGENTS.md` Commands says to check an installed package
  from a worktree or a release tag with an isolated `UV_TOOL_DIR` so the host's declared
  tool install is not changed.

## Risks / Trade-offs

- Adding a tool enlarges `.config/mise/mise.lock` by three platform entries; the lock
  stores checksums and URLs only.
- The guide's platform sentence repeats the toolchain spec's list; the spec remains the
  declaration the lock follows.

## Verification

- A test in `tests/test_guide.py` checks that the README and both docs indexes name the
  judge-proposals section, and that both guides state the supported platforms.
- `mise lock --dry-run` shows no change after the lock is written.
- The suite, ruff check and format, strict OpenSpec validation and the format check pass.
