## 1. Argument checks

- [x] 1.1 Refuse `aliases` in `append` unless the kind sets `alias` and has a `prefix`; pass
      aliases from `_store` only for such a kind.

## 2. Tests

- [x] 2.1 Test that `append` refuses `aliases` for a kind with `alias` true and no `prefix`,
      before creating the ledger.

## 3. Verification

- [ ] 3.1 Run the repository check; done when `mise run check` reports no failure.
- [ ] 3.2 Run the readiness proof on the committed head; done when it reports pass.
