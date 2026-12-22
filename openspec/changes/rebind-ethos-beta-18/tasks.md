## 1. The pin and the declaration

- [x] 1.1 Pin ETHOS 0.2.0-beta.18 in `.config/mise/config.toml` and regenerate `mise.lock`; done
      when every locked ETHOS archive names beta.18 on the three supported platforms and no other
      tool's entry changed. (2026-12-22: `mise lock` rewrote only the ETHOS entry for `linux-arm64`,
      `linux-x64` and `macos-arm64`; commit `8f401d8`.)
- [x] 1.2 Install the locked toolchain and declare `[screen] modules = ["src/symphron/screen/"]`
      in `.ethos/profile.toml`; done when `mise install --locked` succeeds and the profile is valid
      on beta.18. (2026-12-22: `mise install --locked` installed beta.18; commit `9b00c95`;
      `ethos status` pass.)
- [x] 1.3 Rebind the repository runtime to beta.18 through the product's own activation route;
      done when `ethos status` reports beta.18 and records a rollback digest. (2026-12-22:
      `adopt --select-runtime` kept beta.15 because the accepted pin is still beta.15; `ethos hook
    install --runtime <beta.18 runtime> --reason …` installed `dcb52b87…` with a successor
      receipt at `.git/ethos/receipts/runtime-selection/0.2.0-beta.15.json`; `CURRENT` names
      `dcb52b87…`, `ROLLBACK` keeps `fda39382…` (beta.15); the lane lease was rebound;
      `ethos --version` reads 0.2.0-beta.18. The first install refused
      `hook_runtime_payload_mismatch`: a `python -I` run had left 336 stdlib `.pyc` files in the
      runtime; removing the `__pycache__` directories restored the declared payload.)

## 2. Verification

- [x] 2.1 Check the repository on the new release; done when `mise run check` passes with
      `ethos --version` reporting 0.2.0-beta.18 and `ethos status` reports no required gap.
      (2026-12-22: `mise run check` passed: `uv lock --check`, the suite, and `openspec validate`
      10 of 10; `ethos status` `pass`.)
