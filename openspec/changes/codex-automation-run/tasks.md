## 1. The scheduled run's prompt

- [x] 1.1 Write a failing test on an invented session in which an automation starts a turn with its prompt and the person then sends a message; done when it fails because the extraction stops on `additional_content.automation_run`.
- [x] 1.2 List `additional_content.automation_run` in the Codex criteria's `injected_kinds`; done when the whole suite passes.
- [x] 1.3 Read the 2026-12-06 local log that holds the kind; done when the extraction returns without an error and counts its two scheduled prompts as injected content, with nothing written to the repository. Read 2026-12-10: before, the run stopped on the first such message; after, 64 messages and 542 injected, two of them this kind.

## 2. Close

- [ ] 2.1 `openspec validate --all --strict` passes and the change is archived into `openspec/specs/`.
