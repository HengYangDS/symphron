## 1. The ends of a turn

- [ ] 1.1 Expect a Claude Code turn that fails or is interrupted, and a Codex turn that is interrupted, to be
      stored; done when the tests fail before and pass after.
- [ ] 1.2 Expect a Hermes turn without an answer to be stored, and one that was stored already to cost no
      second update; done when the tests fail before and pass after.

## 2. The entries

- [ ] 2.1 Expect the installation to write, check and remove the four entries; done when its tests pass.

## 3. Documents

- [ ] 3.1 Bring the guides and `CHANGELOG.md` in line; done when the guide tests pass.

## 4. Verification

- [ ] 4.1 Check the repository; done when the three commands of `mise run check` pass.
- [ ] 4.2 Independent read-only review of the Change; done when each finding is answered in code or in the
      design.
