# Tasks

## 1. Specification

- [x] 1.1 Write the `record` capability delta under `openspec/changes/restatement-text-binding/specs/record/spec.md` and pass `openspec validate --all --strict`.

## 2. State computation

- [x] 2.1 Add failing tests for text binding in `tests/test_state_text_binding.py`: a unique text match binds to the entry's latest version before the restatement and shows awaiting answer; a text that fits two entries binds neither and is listed in `unresolved` with both entries; a text matching no reading binds nothing and is not unresolved; a version written after the restatement is not matched; only the latest version before the restatement is matched; a marked restatement still binds by its marker; a typed confirmation after a text-bound restatement confirms its version; a typed confirmation after two text-bound restatements binding different versions confirms neither.
- [x] 2.2 Implement text binding in `record/state.py`: strip the leading restatement phrase and colon, compare collapsed text with each entry's latest version written before the restatement, add `States` and `Unresolved`, and key typed confirmation on bound versions; export them from `symphron.record`.
- [x] 2.3 Run the state tests and the full test suite; all pass.

## 3. Projection and status

- [x] 3.1 Add failing tests: `project` shows the computed state for an item whose identifier no marker can name and no longer writes "cannot be confirmed"; `record status` reports unresolved restatements with their entries and reports a fault when the state cannot be computed.
- [x] 3.2 Implement the projection change in `record/view.py` and the status change in `record/registry.py` and `cli.py`.
- [x] 3.3 Run the projection, status and full test suites; all pass.

## 4. Documentation

- [x] 4.1 Update the restatement convention and explanation in `docs/en/guide.md` and `docs/zh/guide.md`, and the restatement samples in `docs/en/case.md` and `docs/zh/case.md`, without markers.
- [x] 4.2 Update the guide and case tests that read those samples; run the full test suite, the linter and the formatter; all pass.

## 5. Review fixes

- [x] 5.1 Log a phrase-led restatement's text whole to the end of its line and name a restatement only by a marker right after its phrase or at its end, in `extraction/questions.py`; cover with tests in `tests/test_questions.py` and an extraction-to-compute test in `tests/test_state_text_binding.py`.
- [x] 5.2 Block promotion on a typed rejection after a turn's restatements bound one version more than once, and treat a restatement row with only one marker field as marked; cover with tests in `tests/test_state_text_binding.py`.
- [x] 5.3 Run the full test suite, the linter, the formatter and `openspec validate --all --strict`; all pass.
