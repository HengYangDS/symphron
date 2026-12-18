## Why

The 2026-12-17 audit plan's W6 `test-truth` sweep lists four items:

- W6.1: one test makes no assertion (`test_an_offer_with_an_unlabeled_option_is_kept_in_the_cursor`
  in `tests/test_ledger_reach.py:313-319`); `json.dumps` being called is not a test.
- W6.2: T-M3–T-M6 name untested spec scenarios. Re-read against the current test suite, T-M3
  (Hermes client-marked control row), T-M5 (questions deadline Unfinished), and T-M6 (extract_hermes
  malformed clarify payloads and branch-cycle guard) are all covered. T-M4 (stored redacted question
  whose text differs on the new read is treated as a new question) is not: the `matches()` path in
  `store_questions` is exercised only when `matches` returns `True`; the case where it returns
  `False` and the question is re-scanned and re-appended has no test.
- W6.3: every fix in W1–W5 must land with a failing test; confirmed by git log.
- W6.4: unproved boundaries listed in the retrospective; no code change.

## What Changes

- The assertion-free test gains an assertion: the cursor dict round-trips through JSON without
  raising.
- A test covers the case where a stored redacted question's re-rendered text does not match
  through its marks, so `store_questions` treats it as a new question and re-scans and re-appends
  it.
- W6.3 and W6.4 are recorded in the design; no code change.
- T-S7–T-S16 and T-N17–T-N20 from the audit plan are out of scope: they are `should`/`nice`
  coverage items with no known defect on a reachable path.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Test-only change; no product behaviour changes.

## Impact

`tests/test_ledger_reach.py` and a new test for `store_questions` redaction matching. No source
file, specification, guide or package metadata changes.
