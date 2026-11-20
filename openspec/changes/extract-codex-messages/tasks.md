## 1. Codex extraction

- [x] 1.1 Write failing tests, with invented fixtures, for every scenario of the spec delta; done when each fails because the function is missing.
- [x] 1.2 Add `criteria/codex.toml` and `extract_codex()`; done when the whole suite passes.
- [x] 1.3 Run it on real session logs outside the repository and compare its counts with an independent tally; done when they agree.
- [ ] 1.4 Observe one live desktop thread with a typed message, a follow-up queued in the app and a message queued by another agent; done when the trigger of each is recorded and the list of own triggers is confirmed or changed.
- [ ] 1.5 Return replies given through Codex's question control as control replies with their question; done when a test with the observed record shape passes.
- [ ] 1.6 Have the list of own triggers reviewed by the agent-runtime and independent reviewers; done when both agree in writing or the list is changed.
- [ ] 1.7 Until the person has agreed to it and task 1.6 is done, nothing that writes a record or builds a view treats a Codex message as own words: such a message is written as origin pending with its trigger as the clue; done when the writer has a test for this and the person's answer is recorded.
- [x] 1.8 Cross-check each `UserMessage` item against the `content_item_kinds` of its `response_item` (`user.text`): a turn whose two counts or two texts differ stops the run; done when tests with invented mismatching records fail before the change and pass after, and a run on real logs stops nowhere. (Run 2026-11-20 on 122 real logs: no stop.)
- [x] 1.9 Return a user message whose turn wrote no completed item, with that fact in its evidence; done when a test fails before the change and passes after, and a run on real logs returns as many messages as an independent count of `user.text` records. (Run 2026-11-20: 144 by both, 6 of them with no completed item.)
