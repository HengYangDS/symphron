## Why

Three gaps remain after the 2026-12-17 plan's `docs-toolchain-fixes` Change and the 0.6.1
release (2026-12-18 retrospective):

- The plan's W5.10 named two things: `openspec` is not pinned in `[tools]`/lock, and the
  mise `fix` task regenerates the lock under `locked = true`. The Change explained only
  the second; `openspec` is still whatever is on PATH (`/opt/homebrew/bin/openspec` 2.4.1
  on this host), so a clean machine without it cannot run `mise run check`.
- The plan's W5.11 named two things: the Chinese guide's `--stats` count, and the README
  and docs indexes omitting the judge-proposals section. The Change fixed only the count.
- The proof's `source-format` gate runs after the archive; two Changes today found a
  format drift after archiving and needed a compensate–format–re-archive cycle. The task
  rules do not state that the format check runs before the archive commit.
- The guides state no supported-platform boundary; the toolchain spec declares
  `linux-arm64`, `linux-x64` and `macos-arm64`, and non-POSIX hosts are untested.
- `AGENTS.md` does not say how to verify an installed package from a worktree or a
  release tag without changing the host's declared tool install (two uv receipt drifts on
  2026-12-18 came from such verifications).

## What Changes

- `.config/mise/config.toml` pins `github:Fission-AI/OpenSpec` at 2.4.1 in `[tools]` and
  `.config/mise/mise.lock` gains its entries for the three declared platforms.
- `README.md`, `docs/en/README.md` and `docs/zh/README.md` name the judge-proposals
  section.
- `openspec/config.yaml` `rules.tasks` gains one rule: run the repository format check on
  changed files before the archive commit.
- Both guides state the supported platforms and that other platforms are not supported.
- `AGENTS.md` Commands gains one line: verify an installed package with an isolated
  `UV_TOOL_DIR`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Documentation, toolchain configuration and agent guidance only; no product
behaviour changes.

## Impact

`.config/mise/config.toml`, `.config/mise/mise.lock`, `README.md`, `docs/en/README.md`,
`docs/zh/README.md`, `docs/en/guide.md`, `docs/zh/guide.md`, `openspec/config.yaml`,
`AGENTS.md`, `tests/test_guide.py`. No source file, specification, ledger or package
metadata changes.
