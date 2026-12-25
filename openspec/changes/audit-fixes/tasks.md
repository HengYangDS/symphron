## 1. A prompt path with a line number

- [x] 1.1 In `tests/test_projection_applicability.py`, hold that a prompt naming `src/app.py:42`
      and `src/app.py:42:7` selects the item that applies to `src/app.py`, and that a token
      without a line number still resolves as before; done when the new test fails on the current
      code.
- [x] 1.2 In `src/symphron/record/view.py`, drop a trailing line and column number in
      `_prompt_paths` before the token is resolved; done when 1.1 passes and the projection and
      applicability tests pass.

## 2. One Symphron entry per event

- [ ] 2.1 In `tests/test_install.py` and `tests/test_install_hermes.py`, hold that an event
      holding the declared Symphron entry and a second Symphron entry is reported `stale` by the
      plan and that an apply leaves exactly one declared entry there; done when the new tests fail
      on the current code.
- [ ] 2.2 In `src/symphron/install/inspect.py` and `src/symphron/install/hermes_hooks.py`, report
      an event `present` only when it holds exactly one Symphron entry and that entry is the
      declared one; done when 2.1 passes and the install tests pass.

## 3. Verification

- [ ] 3.1 Run the whole suite, `mise run check`, `openspec validate --all --strict` and the
      readiness proof; done when each reports pass.
