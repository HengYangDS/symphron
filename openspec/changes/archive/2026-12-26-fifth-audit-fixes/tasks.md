## 1. Command line, screen and reading

- [x] 1.1 Write failing tests for `wrap` with tabs, cross-record `destination list` ordering,
      `LedgerBusy`, empty flag values, `--limit` spellings, `--json` position, emoji width,
      one-line logs, `local_stamp`, colon fields, bold-looking labels, continuations, body NUL,
      `_sentence`, `_prompt_paths`, refused reserved keys and `read_record` home errors.
- [x] 1.2 Fix `screen/layout.py`, `screen/logs.py`, `screen/__init__.py`, `cli.py`,
      `record/destinations.py`, `record/paths.py`, `record/registry.py` and `record/view.py`;
      done when task 1.1's tests pass.

## 2. Record core and delivery

- [x] 2.1 Write failing tests for field NUL, `held()` validation, same-second control reply,
      replacement projection held reset, non-reading rows, partial restatement marks,
      `QUESTION_ROW`, head `lines`, absolute `Plan`, import rollback, init existing ledgers,
      own word rows, store rollback, status failure, destination marks and `forget` failure.
- [x] 2.2 Fix `record/item_fields.py`, `record/view.py`, `record/state.py`, `record/rows.py`,
      `record/record.py`, `record/registry.py`, `record/item_import.py`, `record/destinations.py`,
      `delivery/session_state.py`, `delivery/context.py` and `delivery/sources.py`; done when
      task 2.1's tests pass.

## 3. Install

- [x] 3.1 Write failing tests for drifted uninstall empty keys, non-mapping Hermes root, legal
      YAML quoting and nested fields, state-directory errors, permission errors, stale record
      hint, trust deadline, unreleased run waiting and resolved folders.
- [x] 3.2 Fix `install/install.py`, `install/hermes_hooks.py`, `install/inspect.py`,
      `install/check.py`, `install/trust.py` and `install/report.py`; done when task 3.1's tests
      pass.

## 4. Extraction

- [x] 4.1 Write failing tests for same-key different content, Hermes deadline copies and roles,
      left-out prior rows, user role, relayed sender, blank clarify answer, replay fast path,
      form answer keys and deadline at EOF.
- [x] 4.2 Fix `extraction/extract.py`, `extraction/extract_hermes.py`,
      `extraction/extract_codex.py`, `extraction/incremental.py` and `delivery/sources.py`;
      done when task 4.1's tests pass.

## 5. Verification

- [x] 5.1 Run the repository check; done when `mise run check` reports no failure.
- [x] 5.2 Run the readiness proof on the committed head; done when it reports pass.
