## 1. Store check

- [x] 1.1 Refuse non-None `aliases` in `_store` unless the kind sets `alias` and has a
      `prefix`.

## 2. Tests

- [x] 2.1 Test that `_store` refuses `aliases` for a kind that does not use them.

## 3. Verification

- [x] 3.1 Run the repository check; done when `mise run check` reports no failure.
- [x] 3.2 Run the readiness proof on the committed head; done when it reports pass.
