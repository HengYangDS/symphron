## 1. Split the near-ceiling test files

- [x] 1.1 Split `tests/test_install.py` into the shared case and four files by job; done when the
      suite passes and every resulting file is under 400 effective lines.
- [x] 1.2 Split `tests/test_judge_proposals.py` into the judge tests, the shared case and the
      proposals listing; done when the suite passes.
- [x] 1.3 Split `tests/test_extract_claude_code.py` and `tests/test_record_in_force.py` by job; done
      when the suite passes.
- [x] 1.4 Split `tests/test_extract_codex.py` and `tests/test_extract_hermes.py` by job; done when
      the suite passes.
- [x] 1.5 Compare the suite's test names before and after the split; done when the sets are equal.
