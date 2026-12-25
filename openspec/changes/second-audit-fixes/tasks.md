## 1. An unreadable hook entry refuses its file

- [ ] 1.1 In `tests/test_install_safety.py`, hold that a hook entry that is not an object with a
      string `command` is refused by `plan` as unknown, reported by `check` as unreadable and
      refused by `apply` with the file unchanged; done when the new test fails on the current
      code.
- [ ] 1.2 In `src/symphron/install/inspect.py`, raise `InstallFault` in `_commands` for such an
      entry; done when 1.1 passes and the install tests pass.

## 2. The check runs the static lint

- [ ] 2.1 In `.config/mise/config.toml`, pin `ruff = "0.17.6"` and add the lint step to
      `[tasks.check]`; regenerate `.config/mise/mise.lock` with `mise lock ruff`; done when
      `mise run check` runs the lint on the pinned ruff and the lock holds the three platforms.
- [ ] 2.2 In `CONTRIBUTING.md` and `openspec/changes/second-audit-fixes/specs/toolchain/spec.md`,
      state the lint step; done when `openspec validate --all --strict` passes.

## 3. The guides name the removed line suffix

- [ ] 3.1 In `tests/test_guide.py`, hold that both guides say a trailing `:line` or
      `:line:column` is removed; done when the new test fails on the current guides.
- [ ] 3.2 In `docs/en/guide.md` and `docs/zh/guide.md`, say that a trailing `:line` or
      `:line:column` is removed from a path named in the prompt; done when 3.1 passes and the
      guide tests pass.

## 4. Verification

- [ ] 4.1 Run `mise run check`, `openspec validate --all --strict`, `ethos prove --readiness
      --execute` and `ethos status`; done when each reports pass.
- [ ] 4.2 Obtain one independent review of the change and resolve its findings.
- [ ] 4.3 Archive the change, run the full proof, land it on `dev`, publish and retire the lane.
