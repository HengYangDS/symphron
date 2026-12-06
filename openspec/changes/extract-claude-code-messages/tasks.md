## 1. Claude Code extraction

- [x] 1.1 Write failing tests, with invented fixtures, for every scenario of `specs/extraction/spec.md`; done when each fails because the module is missing.
- [x] 1.2 Add `criteria/claude_code.toml` and `extract()` until the tests pass; done when `python3.12 -m unittest discover -s tests` reports no failure.
- [x] 1.3 Run the extraction on one real session record outside the repository and compare its counts with an independent tally of the record's origin fields; done when the counts agree or each difference is explained in the change.
- [x] 1.5 Keep a message sent while the agent was working (stored as a queued attachment, not as a user record); found on a real record on 2026-11-19, where 12 of the person's messages and 39 relayed ones were stored this way and had been missed; done when the test passes and the counts agree with an independent tally.
- [x] 1.4 Decide, from the versions seen in real records, how a client version outside the checked list is handled, and add the test and the behavior. (A record of type system carries the client `version`; a version outside `checked_versions` is counted as `unchecked_version` and the run continues, so an unlisted version reports itself instead of stopping extraction. Versions seen in real records: 2.1.331.)
- [x] 1.6 Cross-check `promptSource` against `origin.kind`: a record whose two fields contradict each other (`origin.kind` human with `promptSource` system) is returned as origin pending and counted; done when a test with an invented contradictory record fails before the change and passes after, and a run on one real record reports zero contradictions. (Run 2026-11-20 on 25 real records: no contradiction, no stop, counts unchanged.)

## 2. Close

- [ ] 2.1 `openspec validate --all --strict` passes and the change is archived into `openspec/specs/`.
