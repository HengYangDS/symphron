## 1. Told value

- [x] 1.1 Add the frozen `Told` value with `to_dict` and strict `from_dict` in
      `delivery/session_state.py`; `held(..., every_turn=False)` returns `Told | None` applying
      the prompt-only rule; `hold` takes `Told`; on-disk keys stay as before.
- [x] 1.2 Make `trouble` take `Told | None`; make `context_of` pass attributes through `Told`
      instead of building or reading the held dict.

## 2. Tests

- [x] 2.1 Add session-state tests: a `Told` round-trips through `hold` and `held` with the old
      keys; a malformed field makes `held` return `None`; `every_turn=True` keeps only `prompt`;
      an old-format held file written by the previous dict writer is read back.

## 3. Verification

- [x] 3.1 Run the repository check; done when `mise run check` reports no failure.
- [ ] 3.2 Run the readiness proof on the committed head; done when it reports pass.
