# Tasks

Each task is test-first: the test is written and seen to fail for the stated reason before the code
changes.

## 1. A child client is not the conversation

- [x] 1.1 Write the failing tests: with a record that lists only the conversation, a client process
      whose environment holds `CLAUDE_CODE_CHILD_SESSION` is not served; one whose environment lacks
      it is served; one whose environment cannot be read is served. Done when the first fails on the
      current code because the hook serves the child.
- [x] 1.2 Name the two variables in `criteria/claude-code.toml`, read the client process's
      environment, and drop the conversation id in `_served` when it holds the variable. Done when
      1.1 passes and the existing conversation tests pass.

## 2. The reader

- [x] 2.1 Write the tests: the current process's environment, read by its id, holds `PATH`; a
      process id that does not exist reads as unknown. Done when both pass on macOS.

## 3. Close

- [x] 3.1 Run the repository's gates and an independent review of the whole Change. Done when each
      review finding is answered in code or in this design.
- [x] 3.2 Run the full proof on the head that answers the review. Done when the proof passes.
