# Tasks

## 1. Presentation package

- [x] 1.1 Add the `screen` capability package under `src/symphron/screen/` with its public surface (`Problem`, `Field`, `Result`, `emit`, `emit_hook`, `configure_logging`, `logger`) in `__all__`, and add `screen` to the capability packages in `tests/test_package_shape.py`; Done when the shape test passes and the names are reachable through the package.
- [x] 1.2 Add failing tests in `tests/test_screen_document.py` for the JSON document: two-space indent, `schema_version` then `ok` before any other key, the command's keys in declared order, UTF-8 characters, one trailing newline, and a refusal's `problem` with `title`, `evidence`, `impact`, `fix`; implement the document rendering; Done when the tests pass.
- [x] 1.3 Add failing tests in `tests/test_screen_frame.py` for the human frame: `<command>: <state>` first line for `ok`, `waiting` and `refused`, reason lines, labelled fields aligned in one column, the `next` field and a refusal's title, `evidence`, `impact`, `fix`; implement the frame rendering; Done when the tests pass.
- [x] 1.4 Add failing tests for layout and colour: East Asian wide characters count as two cells; width comes from the terminal size, then `COLUMNS`, then 80; values wrap only on a terminal with continuation aligned to the value column; fewer than 20 value cells stack label above value; piped output has no ANSI escape, no wrapping and no cut; colour only on a terminal with `NO_COLOR` unset and `TERM` not `dumb`; implement layout and colour; Done when the tests pass.
- [x] 1.5 Add failing tests for `emit_hook`: the Hermes `context` object and the Claude Code/Codex `hookSpecificOutput` object, two-space indent, one trailing newline, no `schema_version` or `ok` key, empty output when there is nothing to deliver; implement `emit_hook`; Done when the tests pass.
- [x] 1.6 Add failing tests in `tests/test_screen_log.py` for `configure_logging`: one handler after repeated calls, a readable record on a terminal, a JSON line on a pipe, `LOG_FORMAT=human|json` overriding the stream with other values ignored, info default with debug set by the caller, structured attributes in the record; implement logger configuration; Done when the tests pass.

## 2. Commands present their results through the screen package

- [x] 2.1 Migrate `symphron install` (plan, apply, uninstall, check) in `cli.py` to build a `Result` and render it through `screen`: `waiting` for a plan and for a check with a fix, `ok` otherwise; the `--json` document carries the existing report keys after the header; usage refusals and `InstallFault` are problems; Done when `tests/test_install_command.py` passes with the new frames and documents and covers both renderings of a refusal.
- [x] 2.2 Migrate `symphron record init`, `extend`, `import`, `render` and `status` in `cli.py` to build results and problems; Done when `tests/test_cli_refusals.py` and the record command tests pass with the new output.
- [x] 2.3 Migrate `symphron destination set`, `destination list` and the `symphron item` commands so `record/destinations.py`, `record/item_cli.py` and `record/item_commands.py` return the facts (ids, agents, local times, texts, item entries) and the screen package formats them; Done when `tests/test_destination_command.py` and `tests/test_item_commands.py` pass with the new output.
- [x] 2.4 Migrate `symphron --version`, `symphron convention`, the top-level usage refusal and the hook commands to the screen package: the human text of version and convention is unchanged, `--json` documents are added, hook output is written by `emit_hook`; Done when `tests/test_cli_refusals.py`, `tests/test_convention.py`, `tests/test_guide.py` and the hook tests pass.
- [x] 2.5 Replace every `print(..., file=sys.stderr)` refusal in `src/symphron/` with a problem rendered through the screen package, with usage refusals exiting 2, fault refusals exiting 1, and a `--json` refusal written to standard output with standard error empty; Done when refusal tests cover both renderings and exit codes for each command and no `print(` remains in `src/symphron/`.
- [x] 2.6 Add the shape test that no module under `src/symphron/` outside `screen/` calls `print`, `sys.stdout.write` or `sys.stderr.write`; Done when the shape test passes and fails when a direct write is added to a module.

## 3. Documentation and verification

- [x] 3.1 Update `docs/en/guide.md`, `docs/zh/guide.md`, `docs/en/case.md` and `docs/zh/case.md` to show the human frame and the `--json` document and to say that a script reads `--json`; Done when every command transcript shown matches the command's actual output.
- [x] 3.2 Run the ETHOS repository paradigm scan (source checkout at `2dca279f2`) on the lane; Done when it reports 0 `screen-output` and 0 `structured-logging` gaps.
- [x] 3.3 Run the full test suite, `ruff check`, `ruff format --check` and `openspec validate --all --strict`; Done when all pass.
