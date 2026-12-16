## 1. A judged turn end reads each ledger once

- [x] 1.1 Write failing tests that a judged Claude Code `Stop` reads `words.jsonl` once and
  `questions.jsonl` once, and that storing questions reads `questions.jsonl` once under its lock;
  done when they fail on the current code with the larger counts.
- [x] 1.2 Let `append(..., keep=...)`, `store_words` and `store_questions` fill a snapshot list,
  make `store_questions` read `committed_entries` once and pass `seen`, and pass the snapshots from
  `hook.handle` through `propose` and `judge_message` into `last_restated`; done when 1.1 passes
  and the whole suite passes.

## 2. Criteria parsed once per process

- [x] 2.1 Write a failing test that two calls of `_criteria("claude-code")` parse the TOML once;
  done when it fails on the current code with two parses. Cache `_criteria` with `functools.cache`;
  done when the test passes.

## 3. The adoption note is replaced in one step

- [x] 3.1 Write a failing test that when replacing `declared.json` fails, the previous note is
  unchanged, no scratch file remains and the command reports the note; done when it fails on the
  current code. Write the note through a scratch file and `os.replace`; done when the test and the
  record init tests pass.

## 4. The projection's fixed length is exact

- [x] 4.1 Write a failing test that a budget one character short of the shortened projection cuts
  a cuttable item so the result fits and is not marked over budget; done when it fails on the
  current code. Derive the fixed length in `view.project`'s `size()` from the four lines `render()`
  joins, and move `tests/test_view_carry.py`'s budget from two characters to one below the length
  it fits at; done when the tests and `tests/test_view.py` pass.

## 5. A NUL byte in a path is a fault or no directory

- [x] 5.1 Write failing tests that a record whose `body` holds a NUL byte raises `ConfigFault`
  from `records()` and is named by the hook on a prompt, and that a payload whose `cwd` holds one
  leaves the hook serving no session without raising; done when they fail on the current code.
  Catch `ValueError` in `_absolute` and in `folder_of`; done when the tests pass.

## 6. A same-length rewrite of the last line is noticed

- [x] 6.1 Write a failing test that a Claude Code record whose last line is replaced in place at
  the same length is read again at the next `Stop` and the new message is stored; done when it
  fails on the current code. Export `still_there` from `symphron.extraction` and check it in
  `hook._claude_code_work`'s end-of-file shortcut; done when the test and `tests/test_hook.py`
  pass.

## 7. Documentation and review

- [x] 7.1 Record the change in `CHANGELOG.md` under `[Unreleased]`; done when the entries name the
  behavior above.
- [x] 7.2 Answer the independent review of the whole change; done when every finding is answered
  in code or in `design.md`; answered in its `Review Answers` and the review-fix commit.
