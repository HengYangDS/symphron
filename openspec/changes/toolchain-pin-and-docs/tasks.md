## 1. Toolchain

- [x] 1.1 Add `github:Fission-AI/OpenSpec` 2.4.1 to `.config/mise/config.toml` `[tools]`
      and regenerate `.config/mise/mise.lock`; done when `mise lock --dry-run` reports no
      change and the lock holds entries for `linux-arm64`, `linux-x64` and `macos-arm64`.

## 2. Documentation

- [x] 2.1 Name the judge-proposals section in `README.md`, `docs/en/README.md` and
      `docs/zh/README.md`; done when a test in `tests/test_guide.py` passes.
- [x] 2.2 State the supported platforms in both guides; done when a test in
      `tests/test_guide.py` passes.

## 3. Rules and guidance

- [x] 3.1 Add the format-check-before-archive rule to `openspec/config.yaml`
      `rules.tasks`; done when the rule names the check and the archive commit.
- [x] 3.2 Add the install-verification line to `AGENTS.md` Commands; done when it names
      an isolated `UV_TOOL_DIR`.

## 4. Verification

- [x] 4.1 Run the suite, ruff check and format, strict OpenSpec validation and the format
      check; done when all pass.
