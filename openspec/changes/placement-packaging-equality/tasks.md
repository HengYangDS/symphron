## 1. Tests

- [x] 1.1 Add `projected(body, counts, *lines)` to `tests/test_state.py`, and replace the
      placement absences and the `verify_quotes` absences in `tests/test_view.py` and
      `tests/test_view_carry.py` with equalities over the whole projection text and the whole
      mapping; done when no `assertNotIn` or `assertIsNone` remains in those tests and the suite
      passes.
- [x] 1.2 Replace the corrected-step absence and the no-version regex in `tests/test_guide.py`
      with the whole block and the complete list of dotted numbers; done when both assertions
      are equalities.
- [x] 1.3 Replace the packaging absence loop in `tests/test_packaging.py` with the closed data
      file list and the equality of the files no ignore line matches; done when the test passes.

## 2. Verification

- [x] 2.1 Run the suite, ruff check and format, strict OpenSpec validation and the format
      check; done when all pass.
- [ ] 2.2 Independent read-only review of the change; done when each finding is answered in
      code or in the design before the archive.
