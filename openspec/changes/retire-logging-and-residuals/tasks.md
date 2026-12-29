## 1. Logging requirement

- [x] 1.1 Remove the diagnostics logging requirement and its code, tests and guide sentences.

## 2. Residual notes

- [x] 2.1 Refuse `wait` with `lock_held` and an alias for an entry without identity in `append`.
- [x] 2.2 Distinguish a repeated child in `split`, refuse `--limit 0`, fix list/show fault
      impacts, and test the offer-withdrawal path.

## 3. Verification

- [ ] 3.1 Run the repository check; done when `mise run check` reports no failure.
- [ ] 3.2 Run the readiness proof on the committed head; done when it reports pass.
