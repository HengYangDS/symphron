## 1. Pin and shared rule

- [x] 1.1 Move `"github:HengYangDS/ethos"` in `.config/mise/config.toml` from 0.2.0 to
      0.3.0-beta.1 and regenerate `.config/mise/mise.lock` with native `mise lock`; done when the
      lock holds 0.3.0-beta.1 for linux-arm64, linux-x64 and macos-arm64 with checksums equal to
      the release's `SHA256SUMS` and `mise lock --check --json` reports no problem. (2026-12-26:
      `mise lock` wrote `lockfile_version = 4`; the three checksums are `729af4f6…`,
      `a8ae0f5e…` and `9ac841d7…`, equal to the release's `SHA256SUMS`; `mise lock --check --json`
      reports no problem; `mise install --locked` installed 8 of 8 tools.)
- [x] 1.2 Move the third-party tools to their latest stable releases admitted by the 24-hour age
      (uv 0.13.15 -> 0.14.0, ruff 0.17.6 -> 0.17.8, OpenSpec 2.4.1 -> 2.4.2) and update `uv.lock`;
      done when `mise lock --check --json` passes and `uv lock --check` passes. (2026-12-26:
      `config.toml` declares uv 0.14.0, ruff 0.17.8 and OpenSpec 2.4.2; `mise lock --check --json`
      passes; `uv lock --upgrade` moved pygments 2.21.0 -> 2.21.1 and `uv lock --check` passes.)
- [x] 1.3 Apply `ethos lane repair-paradigm --apply` so `openspec/config.yaml` carries the new
      shared design rule on derived measures and protected outcomes; done when the paradigm
      report has no required gap and `openspec/config.yaml` carries the rule in its design rules.
      (2026-12-26: the apply reported `repaired` for
      `repository_paradigm_openspec_rules:openspec/config.yaml:rules.design` and added the rule
      after the two existing design rules; `ethos status --json` reports `pass` with no required
      gap.)
- [x] 1.4 Rebind the repository runtime to 0.3.0-beta.1 with `ethos hook install` and record the
      rollback digest; done when `ethos status --json` reports 0.3.0-beta.1 with no required gap.
      (2026-12-26: `ethos hook install --runtime <0.3.0-beta.1 runtime> --reason …` selected
      digest `afc4dcbf…` (source commit `c007b088`) and wrote the successor receipt
      `.git/ethos/receipts/runtime-selection/0.2.0.json`; `CURRENT` names `afc4dcbf…` and
      `ROLLBACK` keeps `2e61104b…` (0.2.0); `ethos --version` reads 0.3.0-beta.1 and
      `ethos status --json` reports `pass` with no required gap.)
- [x] 1.5 Record the move under `Unreleased` in `CHANGELOG.md`; done when
      `ethos lane format --check --json` passes. (2026-12-26: `Unreleased` has a `Changed` entry
      for the pin, the shared rule and the tool moves.)

## 2. Verification

- [x] 2.1 Check the repository on 0.3.0-beta.1; done when `mise run check` passes and
      `ethos prove --readiness --execute` passes. (2026-12-26 on commit `a663707`:
      `mise run check` passed: `uv lock --check`, ruff, the suite and
      `openspec validate` 10 of 10; readiness passed with no gap.)

Workflow follow-up, not tasks: archive, one full proof of the archive head, landing on `dev`,
publication to the forge, and the Lane's retirement.
