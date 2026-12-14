## 1. One source for the version

- [x] 1.1 Write a test that `pyproject.toml` names no version, declares it dynamic and reads it from `VERSION` by a pattern that yields the file's version; done when it fails on the current code for the stated reason. (2026-12-14: both checks failed; `pyproject.toml` and `uv.lock` each held `0.4.0`.)
- [x] 1.2 Declare the version dynamic in `pyproject.toml` and lock again; done when the test passes with the full suite and `uv lock --check` passes. (2026-12-14: `uv lock --offline` removed only the project's version line; the suite and the check pass, with the host's uv and the pinned 0.13.13.)
- [x] 1.3 Add the `[Unreleased]` entries for this change and for `status-in-local-time`; done when both are listed. (2026-12-14: both under `### Changed`.)

## 2. Close

- [x] 2.1 Answer the independent review of the whole change; done when every finding is answered in code or in this design. (2026-12-14: nothing blocking; four findings answered in `design.md`, one of them in the test.)
- [x] 2.2 Pass the full proof of the change head; done when `ethos prove --full` reports `proven`. (2026-12-14: `f25851b` proven, admitted 08:25:08, released 08:26:12.)
