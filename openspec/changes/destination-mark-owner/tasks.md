## 1. Mark, input and layers

- [ ] 1.1 In `record/destinations.py`, add `Mark`; make `mark` and `awaiting` use it; give
      `applied` a `words` input; move `section` to `delivery/destination_section.py` and
      `command` with its usage to `record/destination_cli.py`.

## 2. Tests

- [ ] 2.1 Add tests that a malformed mark is a fault for `mark` too, and move the section
      tests to the delivery module.

## 3. Verification

- [ ] 3.1 Run the repository check; done when `mise run check` reports no failure.
- [ ] 3.2 Run the readiness proof on the committed head; done when it reports pass.
