## 1. The mocked deadline

- [ ] 1.1 In `tests/test_install_trust.py`, mock `DEADLINE` to 5 seconds in both timing tests and
      derive their expected message and elapsed bound from it; done when the two tests pass
      repeatedly and the install trust tests pass.

## 2. Verification

- [ ] 2.1 Run `mise run check`, `openspec validate --all --strict`, `ethos prove --readiness
      --execute` and `ethos status`; done when each reports pass.
- [ ] 2.2 Obtain one independent review of the change and resolve its findings.
- [ ] 2.3 Archive the change, run the full proof, land it on `dev`, publish and retire the lane.
