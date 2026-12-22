## 1. Tests

- [x] 1.1 In `tests/test_destinations.py` expect `decided("好。")`, `decided("继续推进。")` and
      `decided("OK!")` to be `acknowledgement`, keep `decided("继续推进吧")` and `decided(7)` as
      `None`, and expect the conventions table and the rule entry to carry version 2; done when
      the test fails before the implementation and passes after.
- [x] 1.2 Update the rule-entry version expectations in `tests/test_destination_command.py`,
      `tests/test_hook.py`, `tests/test_hook_codex.py` and `tests/test_hook_hermes.py` to 2; done
      when the suite passes.

## 2. Implementation and documents

- [x] 2.1 Drop punctuation in `destinations.decided` and set `rule_version = 2` in
      `src/symphron/conventions.toml`; done when the suite passes.
- [x] 2.2 Update the acknowledgement requirement and its "outside the list" scenario in the
      change's delta `specs/record/spec.md` (the accepted spec takes it at archive), and the
      paragraph in `docs/en/guide.md` and `docs/zh/guide.md`; done when strict OpenSpec
      validation and the guide tests pass.

## 3. Verification

- [x] 3.1 Run the suite, ruff check and format, Prettier check, strict OpenSpec validation and
      `ethos prove --readiness`; done when all pass.
- [x] 3.2 Independent read-only review of the change; done when each finding is answered in code
      or in the design before the archive.
