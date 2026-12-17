# Design

## Context

The ETHOS paradigm caps each file at 500 effective code lines, and the pre-commit hook refuses a
commit whose staged file exceeds it. The gate tripped on test files twice in two days
(`tests/test_hook.py` on 2026-12-16, `tests/test_record_in_force.py` on 2026-12-17), each time while
adding tests near the end of a large file. The deep retrospective of 2026-12-17 named the root fix:
smaller test files by job.

Measured with ETHOS's `effective_code_lines_for_source` on the accepted head `6ba289e`, six test
files hold 450 or more effective lines: `tests/test_install.py` (494),
`tests/test_judge_proposals.py` (492), `tests/test_extract_claude_code.py` (488),
`tests/test_record_in_force.py` (476), `tests/test_extract_codex.py` (452) and
`tests/test_extract_hermes.py` (452). No file exceeds 500.

## Goals / Non-Goals

**Goals:**

- Every test file that held 450 or more effective lines holds well under 400 after the split, cut
  along the jobs its tests already cover, each new file named for its job.

**Non-Goals:**

- No new test, no changed assertion, no changed product code.
- Source files near the ceiling (`src/symphron/cli.py` at 471, `src/symphron/record/record.py` at
  463) are not split here: splitting a source module moves code between owners, which is a separate
  change.

## Decisions

- **Split by job, not by line count.** Each split follows the jobs the file's own comments and
  class names already state:
  - `tests/test_install.py`: the shared invented home goes to `tests/install_case.py`; the plan and
    apply tests stay, the uninstall tests move to `tests/test_install_uninstall.py`, the check tests
    (with the record reports and reply-form checks) to `tests/test_install_check.py`, and the
    command tests to `tests/test_install_command.py`.
  - `tests/test_judge_proposals.py`: the shared stub sidecar and case go to `tests/judge_case.py`;
    the `symphron proposals` listing moves to `tests/test_proposal_listing.py`.
  - `tests/test_extract_claude_code.py`: the tests of how the record is read and where it stops move
    to `tests/test_extract_claude_code_records.py`; the helpers (`SESSION`, `user`,
    `assistant_tool_use`, `run_on`) stay in the main file, where other test modules import them.
  - `tests/test_record_in_force.py`: `DefectsFoundByReview` moves to `tests/test_record_reports.py`
    and `WhereTheLineGoes` to `tests/test_record_line.py`; `Case` stays, where other test modules
    import it.
  - `tests/test_extract_codex.py`: the thread tests move to `tests/test_extract_codex_thread.py` and
    the completed-record tests to `tests/test_extract_codex_completed.py`.
  - `tests/test_extract_hermes.py`: `ReadFromAPlace` moves to `tests/test_extract_hermes_place.py`.
- **Only the moves.** Each moved test keeps its name and body. A test module that other test files
  import keeps every attribute they read (`claude_code.SESSION`, `judge_tests.JudgeCase`, `Case`,
  and so on). One other test file changes: `tests/test_every_record_is_accounted_for.py` read the
  codex helpers through `test_extract_codex`, and now imports them from `codex_records`, their
  owner, because the split leaves the main module importing only what its own tests use.

## Risks / Trade-offs

- A test silently lost or renamed → the set of test names before and after the change is compared
  and must be identical.
- An import left unused in a split file → the static gate (ruff) refuses it, so each split file
  carries only the imports it uses.
