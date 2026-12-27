## 1. Walker

- [x] 1.1 Add `extraction/claude_code.py` with `ClaudeCodeRecord(result, log, state=None)` and
      its `feed`, `finish` and `state`; move the words and questions readers inside it as
      private collaborators; remove the old `ClaudeCodeWords` and `ClaudeCodeQuestions` classes.
- [x] 1.2 Route `extract_claude_code`, `read_claude_code_questions` and `read_claude_code`
      through the walker; keep `read_claude_code_questions` a thin public wrapper.

## 2. Cursor

- [x] 2.1 Replace `Cursor.words` and `Cursor.questions` with one `state`, one legacy replay
      path and one `seen` rule; convert old cursors on read; update `delivery/sources.py` and
      the tests that read cursor state.

## 3. Tests

- [x] 3.1 Add walker tests: one record judged by both readers, a record written again with the
      same signature skipped, a record written again with another signature raising
      `UnknownFormat`, and an old-format cursor rebuilt without returning stored rows.

## 4. Verification

- [x] 4.1 Run the repository check; done when `mise run check` reports no failure.
- [ ] 4.2 Run the readiness proof on the committed head; done when it reports pass.
