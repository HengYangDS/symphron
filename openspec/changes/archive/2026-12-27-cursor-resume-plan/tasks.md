## 1. Resume plan and walker state

- [x] 1.1 In `extraction/claude_code.py`, add `Offered`, `ClaudeCodeRecord.from_state`,
      `kept_state` and `has_marks`; use named offer fields throughout the walker.
- [x] 1.2 In `extraction/incremental.py`, add `Resume` and `Cursor.resume`; make
      `read_claude_code` read from the plan and build its next cursor with it.

## 2. Tests

- [x] 2.1 Add tests for the resume plan shapes, for walker state reading and writing, and for
      the offer round trip.

## 3. Verification

- [x] 3.1 Run the repository check; done when `mise run check` reports no failure.
- [x] 3.2 Run the readiness proof on the committed head; done when it reports pass.
