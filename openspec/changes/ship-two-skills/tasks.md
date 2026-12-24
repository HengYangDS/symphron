## 1. The skills and the install

- [ ] 1.1 Expect the package to hold `symphron-record` and `symphron-closeout`, each a `SKILL.md`
      whose front matter names it and whose text only calls the `symphron` command; done when the
      packaging test lists both files and passes.
- [ ] 1.2 Expect a plan to report each present agent's skills as `would write`, `would replace` or
      `present` and an absent agent to get none; done when the tests fail before and pass after.
- [ ] 1.3 Expect an apply to write the exact packaged text for each present agent, replace a
      different file with a backup, and restore or remove it on uninstall, pruning an empty skill
      folder; done when the tests pass.
- [ ] 1.4 Expect `--check` to report each present agent's skills as `matching`, `different` or
      `absent`, with the file named; done when the tests pass.
- [ ] 1.5 Expect a failed apply to remove the skill files and folders it created; done when the
      test passes.
- [ ] 1.6 Bring both guides and `CHANGELOG.md` in line; done when the guide tests pass.

## 2. Verification

- [ ] 2.1 Check the repository; done when `mise run check` passes.
- [ ] 2.2 Independent read-only review of the Change; done when each finding is answered in code
      or in the design.
