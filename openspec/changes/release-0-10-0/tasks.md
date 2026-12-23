## 1. The release

- [ ] 1.1 Set `VERSION` to `0.10.0`; done when `tests/test_packaging.py` passes.
- [ ] 1.2 Move the entries of `[Unreleased]` in `CHANGELOG.md` to a `[0.10.0]` section dated
      2026-12-23; done when `[Unreleased]` is empty and the Markdown gates pass.

## 2. Verification

- [ ] 2.1 Check the repository; done when the three commands of `mise run check` and
      `ethos prove --readiness` pass.
