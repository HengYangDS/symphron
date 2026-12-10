# Tasks

## 1. The move

- [x] 1.1 Create `reading`, `record`, `extraction`, `delivery` and `install` under `src/symphron/`, move the modules into them with `git mv`, and give each package an `__init__.py` that re-exports its public names; done when all five packages import from a fresh interpreter. Done 2026-12-10: every module moved by `git mv`, each package declares `__all__`, and the suite's packaging test builds a wheel that carries them.
- [x] 1.2 Point every import in `src` at the packages, including the two lazy imports in `cli.py`; done when `python -m symphron.cli` still reports its usage and the suite passes. Done 2026-12-10: `python -m symphron.cli --help` prints its usage; `cli.py` imports `symphron.delivery.hook` so a patched `handle` is still reached.

## 2. Tests and their imports

- [x] 2.1 Rewrite the tests' imports to the packages; done when the whole suite passes unchanged in what it asserts. Done 2026-12-10: 476 tests pass on 3.14.10; the four patched private names now spell their module path.
- [x] 2.2 Add `tests/test_package_shape.py` for the three rules; done when it passes on the moved tree and, with one module placed deliberately outside a package, fails and names it. Done 2026-12-10: a temporary `src/symphron/stray.py` failed the test by name and was removed.

## 3. Checks

- [x] 3.1 Run the suite on the pinned interpreter, `openspec validate --all --strict`, the static gate and `ethos lane format --check`; done when all pass. Done 2026-12-10 on `dd936d4`: 476 tests pass in 18.6 s on 3.14.10, ruff `E,F,B,I,UP` clean, `openspec validate` 8 of 8, `lane format --check` passed.
- [x] 3.2 Read the documents that name module paths (`AGENTS.md`, `docs/en/guide.md`, `docs/zh/guide.md`, `README.md`) and correct any that the move made wrong; done when a search for the old paths finds only archived Changes. Done 2026-12-10: the search finds this Change's own design and the archived `2026-12-08-install-command`, whose `symphron.install` the move kept valid.

## 4. Review and close

- [x] 4.1 An independent reviewer reads the whole change; done when findings are answered in code or design. Done 2026-12-10: `ocr` read `ee65497..bba6a3c` and raised one low finding — the two reader modules share their names with their functions. Its suggested rename was tried and withdrawn because the write gate reads it as a deleted input; the design records that reason and the paths that reach the modules.
- [x] 4.2 Archive the Change; done when the archive succeeds with every box ticked. Done 2026-12-10: every box above is ticked and the archive runs on this head.
