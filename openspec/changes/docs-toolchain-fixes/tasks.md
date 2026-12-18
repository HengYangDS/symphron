## 1. Documentation corrections

- [x] 1.1 Give the case's session snippet its `[[record]]` table header in both languages; done
      when each snippet parses as TOML the configuration reader accepts.
- [x] 1.2 State in both guides that the configuration lives in `~/.config/symphron/` by default
      and in the folder `SYMPHRON_HOME` names otherwise; done when the ledgers' location sentence
      names the folder.
- [x] 1.3 Append the Chinese-document exception to the repository's language rule in AGENTS.md;
      done when the rule names `docs/zh/`.
- [x] 1.4 Count the `--stats` measures without a false number in the Chinese guide; done when
      the sentence lists exactly the groups it names.

## 2. Toolchain comment

- [x] 2.1 State in the mise `fix` task's comment that `locked = true` binds installation while
      `fix` regenerates the lock; done when the comment says both.

## 3. Verification

- [ ] 3.1 Run the suite, ruff check and format, strict OpenSpec validation and the format check;
      done when all pass.
