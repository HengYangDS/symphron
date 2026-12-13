# Tasks

Each task is test-first: the test is written and seen to fail for the stated reason before the code
changes.

## 1. The answer rule

- [x] 1.1 Write the failing tests: a typed confirmation then a later control rejection ends `void`;
      a control rejection then a later typed confirmation ends `confirmed`; two answers of one form
      that bind one version at the same moment and disagree raise `StateFault`. Done when all three
      fail on the current code for that reason.
- [x] 1.2 Record every bound answer as a candidate and resolve each version by its latest moment.
      Done when 1.1 passes and every existing agreement and approval test passes, the one changed by
      decision 2 aside.

## 2. One classifier

- [x] 2.1 Write the failing tests: "认可这一版。" through a control confirms; "同意，但第三句要改" typed
      confirms nothing; "对，" through a control confirms as "对". Done when each fails for that
      reason.
- [x] 2.2 Merge the two confirmation lists in `conventions.toml` and match the whole answer after
      trimming, collapsing and dropping trailing sentence punctuation. Done when 2.1 passes and
      `test_state_approval.py` passes.

## 3. The guard from the criteria

- [x] 3.1 Write the failing tests: a Hermes `clarify` answer after another prose question confirms;
      a `wrap_up` answer there is reported to verify; a control the criteria do not name gets the
      guard. Done when the clarify test fails for that reason.
- [x] 3.2 Make `record.form_controls()` public and decide the guard from it. Done when 3.1 passes.

## 4. What stops

- [x] 4.1 Write the failing tests: a control reply without `question` or `control` raises
      `StateFault`; a question whose text names two versions binds none and reports to verify. Done
      when both fail for that reason.
- [x] 4.2 Implement both. Done when 4.1 passes.

## 5. Store and computation agree

- [x] 5.1 Write the failing tests: a reading with a time without a zone is refused by
      `store_readings`; an identifier holding a space is refused; a reading `store_readings` writes
      passes `compute`. Done when the two refusals fail on the current code.
- [x] 5.2 One check for both. Done when 5.1 passes.

## 6. The body

- [x] 6.1 Write the failing tests: `- **Reading（inference, likely）** — …` is read as the reading;
      `- **Words** — …` gives its quotes; a bold field given beside its colon form stops the read; the
      projection says a reading under `D-79b` cannot be confirmed. Done when each fails for that
      reason.
- [x] 6.2 Implement. Done when 6.1 passes and the pilot lists on this host parse, with every reading
      in the bold form read (checked outside the repository; their words cannot enter it).

## 7. Text and indexing

- [x] 7.1 Write the failing tests: a restatement wrapped between two Chinese characters holds the
      stored reading; 16000 versions compute in under two seconds. Done when the wrap test fails and
      the 16000-version test takes over two seconds on the current code.
- [x] 7.2 One `collapse` (state.py, used by `view.py`), one cached `conventions()` for the package, a
      running set and index lists. Done when 7.1 passes and copies of the pilot ledgers compute the
      same states as before the change.

## 8. Proof

- [x] 8.1 `PYTHONPATH=src python3.14 -m unittest discover -s tests` passes; `openspec validate --all
      --strict` passes; ruff's E, F, B, I and UP rules and `ruff format --check` are clean at 100
      columns. Done when the three commands pass on the final tree.
- [x] 8.2 The projection of each pilot list runs from the worktree on copies of its ledgers and shows
      its bold readings and, for identifiers no marker can name, that they cannot be confirmed. Done
      when the output names them and the run exits 0.
- [ ] 8.3 One independent review of the whole change by a reviewer that has not seen it; its findings
      answered in code or in this design. Done when every finding has an answer.
