## 1. The pin

- [ ] 1.1 Move the ETHOS pin in `.config/mise/config.toml` to `0.2.0` and regenerate
      `mise.lock`; done when every locked ETHOS archive names 0.2.0 on the three supported
      platforms, `mise lock --check --json` reports no problem, and no other tool's entry
      changed.
- [ ] 1.2 Rebind the repository runtime to 0.2.0 through the product's own activation route;
      done when `ethos status` reports 0.2.0 and records a rollback digest.

## 2. Verification

- [ ] 2.1 Check the repository on 0.2.0; done when `mise run check` passes with
      `ethos --version` reporting 0.2.0, readiness passes, and the full proof is proven on the
      landed head.
- [ ] 2.2 Land, close out, publish and retire the lane; done when dev and main at the landed
      head and the lane is gone from `git worktree list`.
