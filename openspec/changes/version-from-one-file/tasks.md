## 1. One source for the version

- [ ] 1.1 Write a test that `pyproject.toml` names no version, declares it dynamic and reads it from `VERSION` by a pattern that yields the file's version; done when it fails on the current code for the stated reason.
- [ ] 1.2 Declare the version dynamic in `pyproject.toml` and lock again; done when the test passes with the full suite and `uv lock --check` passes.
- [ ] 1.3 Add the `[Unreleased]` entries for this change and for `status-in-local-time`; done when both are listed.

## 2. Close

- [ ] 2.1 Answer the independent review of the whole change; done when every finding is answered in code or in this design.
- [ ] 2.2 Pass the full proof of the change head; done when `ethos prove --full` reports `proven`.
