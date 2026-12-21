## 1. The release

- [x] 1.1 Set `VERSION` to `0.7.0`; done when `tests/test_packaging.py` passes.
- [x] 1.2 Add a `[0.7.0]` section dated 2026-12-21 to `CHANGELOG.md` with the entries from the
      eight Changes since `0.6.2`; done when `[Unreleased]` is empty and the Markdown gates pass.

## 2. Verification

- [x] 2.1 Run the suite, `ethos prove --readiness`, strict OpenSpec validation and
      `ethos lane format --check` on the changed files; done when all pass.
