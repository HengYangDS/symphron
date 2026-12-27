## 1. Shapes and renderer

- [x] 1.1 In `install/report.py`, add the report and record dataclasses with `to_dict()`;
      make the four renderers read attributes and derive `keys` from `to_dict()`.
- [x] 1.2 Make `plan`, `apply`, `uninstall` and `check` return the dataclasses; update
      `inspect.agent_entry` and any caller that builds report dicts.

## 2. Tests

- [x] 2.1 Add tests building each report value by hand (optionals absent and present) and
      asserting the rendered fields, state and keys; move the install tests to attribute
      access.

## 3. Verification

- [x] 3.1 Run the repository check; done when `mise run check` reports no failure.
- [ ] 3.2 Run the readiness proof on the committed head; done when it reports pass.
