## 1. Toolchain

- [ ] 1.1 Pin ETHOS `0.2.0-beta.14` and declare `lockfile_platforms` in `.config/mise/config.toml`; done when `mise ls --current` in the lane reports `0.2.0-beta.14`.
- [ ] 1.2 Regenerate `.config/mise/mise.lock` with `mise lock`; done when every tool has exactly the three declared platforms and `mise install --locked` succeeds.

## 2. Checks

- [ ] 2.1 Run `mise run check` in the lane; done when the lock check, the suite and `openspec validate --all --strict` pass.
