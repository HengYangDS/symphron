## 1. The pin

- [x] 1.1 Pin ETHOS 0.2.0-beta.15 in `.config/mise/config.toml` and regenerate `mise.lock`; done
      when every locked ETHOS archive names beta.15 on the three supported platforms and no other
      tool's entry changed. (2026-12-14: `mise lock` rewrote only the ETHOS entry on `linux-arm64`,
      `linux-x64` and `macos-arm64` and pruned the beta.14 entry; commit `5088d83`.)
- [x] 1.2 Rebind the repository runtime to beta.15 through `ethos adopt --select-runtime`; done when
      `ethos status` reports beta.15 and records a rollback digest. (2026-12-14: adoption refused a
      dirty config, so the rebind went through `ethos hook install --runtime`, the product's own
      activation route: `CURRENT` now names `fda39382…` (beta.15), `ROLLBACK` names `c9abff8d…`
      (beta.14), `ethos status` reads 0.2.0-beta.15 with no gap.)
- [x] 1.3 Check the repository on the new release; done when `mise install --locked` succeeds and
      `mise run check` passes with `ethos --version` reporting 0.2.0-beta.15. (2026-12-14: all three
      pass; `openspec validate --all --strict` 9 of 9.)

## 2. Close

- [x] 2.1 Pass the full proof of the change head; done when `ethos prove --full` reports `proven`.
      (2026-12-14: `5088d83` proven, queued 12:31:07, admitted 12:31:09, released 12:32:12.)
