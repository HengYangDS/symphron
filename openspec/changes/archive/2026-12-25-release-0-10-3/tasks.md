## 1. The release

- [x] 1.1 Set `VERSION` to `0.10.3`; done when `tests/test_packaging.py` passes.
- [x] 1.2 Add a `[0.10.3]` section dated 2026-12-25 to `CHANGELOG.md` under `[Unreleased]`, naming
      the Changes since `0.10.2` that a person notices; done when `[Unreleased]` is empty and the
      Markdown gates pass.

## 2. Verification

- [x] 2.1 Check the repository; done when the three commands of `mise run check` pass.
- [x] 2.2 Run the readiness proof on the committed head; done when it reports pass.
