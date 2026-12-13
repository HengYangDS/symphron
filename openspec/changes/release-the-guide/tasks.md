## 1. The version flag

- [x] 1.1 Write tests for `symphron --version`, installed and not installed; done when they fail on the current code for the stated reason. (2026-12-14: both failed; the metadata lookup was never called.)
- [x] 1.2 Implement the flag in `src/symphron/cli.py`; done when the tests pass with the full suite. (2026-12-14: 629 tests pass.)
- [x] 1.3 End the guide's install step with `symphron --version`, in English and in Chinese; done when `tests/test_guide.py` passes. (2026-12-14: passes within the suite.)

## 2. The release

- [x] 2.1 Set `VERSION`, `pyproject.toml` and `uv.lock` to `0.4.0`; done when all three read `0.4.0` and `uv lock --check` passes. (2026-12-14: `uv lock` changed only the project entry; the check passes.)
- [x] 2.2 Write the `[0.4.0]` section in `CHANGELOG.md`, dated the release day, holding what `[Unreleased]` held and the new flag; done when the section exists and `[Unreleased]` is empty. (2026-12-14: dated 2026-12-14; `[Unreleased]` is empty.)

## 3. Close

- [x] 3.1 Answer the independent review of the whole change; done when every finding is answered in code or in this design. (2026-12-14: four minor findings, answered in `design.md`.)
- [x] 3.2 Pass the full proof of the change head; done when `ethos prove --full` reports `proven`. (2026-12-14: `f1dfc0f` proven, admitted 06:47:41, released 06:48:46.)
