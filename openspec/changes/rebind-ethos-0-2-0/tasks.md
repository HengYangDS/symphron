## 1. The pin

- [x] 1.1 Move the ETHOS pin in `.config/mise/config.toml` to `0.2.0` and regenerate
      `mise.lock`; done when every locked ETHOS archive names 0.2.0 on the three supported
      platforms, `mise lock --check --json` reports no problem, and no other tool's entry
      changed. (2026-12-23: commit `a7c3569`; `mise lock` pruned the 0.2.0-beta.18 entry and
      rewrote only the ETHOS entry for `linux-arm64`, `linux-x64` and `macos-arm64`, with
      checksums `0f88683a…`, `561012de…` and `c1f2e4bb…`; `mise lock --check --json` reports
      no problem on any of its 15 tool entries; `mise install --locked` installed 0.2.0.)
- [x] 1.2 Rebind the repository runtime to 0.2.0 through the product's own activation route;
      done when `ethos status` reports 0.2.0 and records a rollback digest. (2026-12-23: a
      `hook install` naming the 0.2.0 runtime directory selected `2e61104b…` and wrote the
      successor receipt `.git/ethos/receipts/runtime-selection/0.2.0-beta.18.json`; `CURRENT`
      names `2e61104b…` and `ROLLBACK` keeps `dcb52b87…` (0.2.0-beta.18); `ethos --version`
      reads 0.2.0; `ethos status` is pass with no required gap.)

## 2. Verification

- [ ] 2.1 Check the repository on 0.2.0; done when `mise run check` passes with
      `ethos --version` reporting 0.2.0, readiness passes, and the full proof is proven on the
      landed head. (2026-12-23: `mise run check` passed: `uv lock --check`, 1134 tests, and
      `openspec validate` 10 of 10.)
- [ ] 2.2 Land, close out, publish and retire the lane; done when dev and main at the landed
      head and the lane is gone from `git worktree list`.
