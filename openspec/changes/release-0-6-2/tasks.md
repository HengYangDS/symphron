## 1. The release

- [ ] 1.1 Set `VERSION` to `0.6.2`; done when `tests/test_packaging.py` passes.
- [ ] 1.2 Add a `[0.6.2]` section dated 2026-12-19 to `CHANGELOG.md` with the entries from
      `toolchain-pin-and-docs`; done when `[Unreleased]` is empty and the Markdown gates pass.

## 2. Verification

- [ ] 2.1 Run the suite, `ethos prove --readiness`, strict OpenSpec validation and
      `ethos lane format --check` on the changed files; done when all pass.
