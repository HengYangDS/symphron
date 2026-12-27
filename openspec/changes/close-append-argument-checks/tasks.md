## 1. Argument checks

- [x] 1.1 Refuse `aliases` without an aliasing kind and `same` without `key` or `kind` in
      `append`; move the refusal test ledger under a new subdirectory.

## 2. Tests

- [x] 2.1 Test that `aliases` with `key` and `same` alone are refused before any directory or
      file is created.

## 3. Verification

- [ ] 3.1 Run the repository check; done when `mise run check` reports no failure.
- [ ] 3.2 Run the readiness proof on the committed head; done when it reports pass.
