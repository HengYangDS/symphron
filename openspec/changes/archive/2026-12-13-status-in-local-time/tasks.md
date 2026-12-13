## 1. The status report's times

- [x] 1.1 Write a test that `record status` states the last update and the last delivery in the host's local time with its offset, and one that a stored time not in the stamp form is shown as stored; done when the first fails on the current code for the stated reason. (2026-12-14: it failed; the report printed `2031-01-01T18:15:00Z`.)
- [x] 1.2 Move the stamp form and its local rendering to `record/registry.py`, use them in the hook and in the report; done when the tests pass with the full suite. (2026-12-14: 632 tests pass.)
- [x] 1.3 Say in the guide, in English and in Chinese, that the report's times are the host's local time; done when `tests/test_guide.py` passes. (2026-12-14: passes within the suite.)

## 2. Close

- [x] 2.1 Answer the independent review of the whole change; done when every finding is answered in code or in this design. (2026-12-14: nothing blocking; six findings answered in `design.md`; 633 tests pass.)
- [x] 2.2 Pass the full proof of the change head; done when `ethos prove --full` reports `proven`. (2026-12-14: `78c69d8` proven, admitted 07:43:18, released 07:44:19.)
