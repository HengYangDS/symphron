Every command here is light.

## 1. The criteria row

- [x] 1.1 In `tests/test_extract_claude_code.py`, hold that a user-role record whose `origin.kind`
      is `auto-continuation`, with prompt source `system`, turn origin `auto_continuation` and the
      record marked as generated, is left out of the messages, counted under
      `origin.kind=auto-continuation`, and that the run continues. Done when the test fails on the
      current criteria for that reason.
- [x] 1.2 In `src/symphron/criteria/claude-code.toml`, give `auto-continuation` the class `other`.
      Done when 1.1 passes and the suite passes.

## 2. Check

- [x] 2.1 Run the suite and `openspec validate --all --strict` on the lane's head. Done when both
      report pass.
