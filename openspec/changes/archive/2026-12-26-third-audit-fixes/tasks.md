## 1. Screen, command line and reading

- [x] 1.1 Write failing tests for a closed output pipe, a closed stdin in `symphron hook`,
      `NO_COLOR=""`, JSON log header keys, the expired-record fix in `record render` and
      `record import`, `cli.py` importing submodules through packages, the top-level usage naming
      `record init`'s flags, `wrap` at width 1 and the literal `NAME` in `record status`.
- [x] 1.2 Fix `screen/__init__.py`, `screen/layout.py`, `screen/logs.py`, `cli.py`, `record/items.py`
      and `record/registry.py`; add the shape test form; done when task 1.1's tests pass.

## 2. Install

- [x] 2.1 Write failing tests for a Hermes flow-mapping item, uninstall on a drifted JSON hooks
      file, an empty matcher group, `hooks: null`, apply against an edit made after the plan, a
      declared entry with extra keys, a non-directory state folder, an absent reply-form block's
      both hashes, a broken allowlist symlink, a created folder removed by uninstall, rollback
      keeping the original error and shell words before the command.
- [x] 2.2 Fix `install/hermes_hooks.py`, `install/install.py`, `install/inspect.py`,
      `install/check.py`, `install/trust.py`, `install/entry_name.py`; done when task 2.1's tests pass.

## 3. Record core

- [x] 3.1 Write failing tests for appending after another-kind entries, an empty-body import, a
      failed first import's backup, a partial destination mark, listing order by time, the backup
      file mode, `_deliveries` without an agent, `item show` with an agreement ledger fault, import
      scratch cleanup, empty `--agent`/`--session`, `record status` behind rows and same-timestamp
      restatements.
- [x] 3.2 Fix `record/record.py`, `record/item_import.py`, `record/item_commands.py`,
      `record/destinations.py`, `record/registry.py`; done when task 3.1's tests pass.

## 4. Extraction

- [x] 4.1 Write failing tests for unshown assistant records, client version counting, Codex id
      collisions across reads, a non-object origin, a Hermes text part with a non-string text, the
      Codex turn clue, a question written again after a read, a Hermes control row without responses,
      a Hermes user row without a uid, large-input indexing, a rewritten form with changed answers
      and an empty content list.
- [x] 4.2 Fix `extraction/extract.py`, `extraction/extract_codex.py`,
      `extraction/extract_hermes.py`, `extraction/questions.py`; done when task 4.1's tests pass.

## 5. View and delivery

- [x] 5.1 Write failing tests for a NUL byte in a prompt path, an indented grammar field after an
      open field, a held file with a non-string prompt and a start time that cannot be read.
- [x] 5.2 Fix `record/view.py`, `delivery/session_state.py`, `delivery/hook.py`; done when
      task 5.1's tests pass.

## 6. Verification

- [x] 6.1 Run the repository check; done when `mise run check` reports no failure.
- [x] 6.2 Run the readiness proof on the committed head; done when it reports pass.
