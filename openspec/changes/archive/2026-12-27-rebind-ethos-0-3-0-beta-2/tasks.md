## 1. Pin and runtime

- [x] 1.1 Move `"github:HengYangDS/ethos"` in `.config/mise/config.toml` from the old pin to
      0.3.0-beta.2 and regenerate `.config/mise/mise.lock` with native `mise lock`; done when the
      lock holds 0.3.0-beta.2 with the checksum equal to the release's `SHA256SUMS` and
      `mise lock --check --json` reports no problem. (2026-12-27: `mise lock` wrote the
      0.3.0-beta.2 entry with checksum `a0915db4…`, equal to the release's `SHA256SUMS`;
      `mise lock --check --json` reported no problem.)
- [x] 1.2 Rebind the repository runtime to 0.3.0-beta.2 with `ethos hook install` and record the
      rollback digest; done when `ethos status --json` reports 0.3.0-beta.2 with no required gap.
      (2026-12-27: `ethos hook install --runtime <0.3.0-beta.2 runtime path> --reason …` selected
      digest `674f379f…` (source commit `86314cde`) and wrote the successor receipt; the runtime
      `CURRENT` reads `674f379f…`.)
- [x] 1.3 Record the move under `Unreleased` in `CHANGELOG.md`; done when the repository's format
      check passes. (2026-12-27: the `Unreleased` `Changed` entry names the pin and the runtime
      rebind; `mise run check` passed.)

## 2. Verification

- [x] 2.1 Check the repository on 0.3.0-beta.2; done when `mise run check` passes and
      `ethos prove --readiness --execute` passes. (2026-12-27 on commit `9323013`: `mise run check`
      passed and readiness passed with no gap.)

Workflow follow-up, not tasks: archive, one full proof of the archive head, landing on `dev`,
and the Lane's retirement.
