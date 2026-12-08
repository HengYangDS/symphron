## 1. Toolchain

- [x] 1.1 Pin ETHOS `0.2.0-beta.14` and declare `lockfile_platforms` in `.config/mise/config.toml`; done when `mise ls --current` in the lane reports `0.2.0-beta.14`. (2026-12-08: reported.)
- [x] 1.2 Regenerate `.config/mise/mise.lock` with `mise lock`; done when every tool has exactly the three declared platforms and `mise install --locked` succeeds. (2026-12-08: four tools, three platforms each, no Windows or musl entry; the locked install exited 0.)

## 2. Checks

- [x] 2.1 Run `mise run check` in the lane; done when the lock check, the suite and `openspec validate --all --strict` pass. (2026-12-08: 195 tests and five items passed.)
