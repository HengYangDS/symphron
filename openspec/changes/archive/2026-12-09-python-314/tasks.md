## 1. The floor

- [x] 1.1 Set the range in `pyproject.toml`, pin Python 3.14.10 in the mise toolchain, point the `check` task, `AGENTS.md` and `README.md` at 3.14, and regenerate `uv.lock` and `mise.lock`; done when `uv lock --check` passes and no tracked file outside the archive names 3.12.
- [x] 1.2 Run the suite and the static gate on 3.14 and answer what ruff's upgrade rules report; done when both pass.

## 2. Close

- [x] 2.1 `openspec validate --all --strict` passes and the change is archived into `openspec/specs/`.
