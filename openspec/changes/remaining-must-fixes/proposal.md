## Why

The whole-repo audit of 2026-12-17 marked eight defects must-fix. The Change `secret-exits-stalls`
takes the secret outlets and three update stalls; this Change takes the rest:

- On a disk that ignores letter case, records `NOTES` and `notes` are both accepted, share one
  ledgers folder and mix their readings; a scope typed in another case is stored as typed and
  never serves the directory.
- The judge judges the messages this update read. A message another session's turn end stored is
  therefore never judged, and with several sessions open a message is silently skipped.
- The judge's context search matches only `type == "user"` records, so a message sent while the
  agent worked (stored as an attachment record) gets no context, and the backward scan has no
  deadline.
- A sidecar answer whose `kind` is not a string raises `TypeError` instead of becoming an
  abstention.
- A form answer that is not a string (`null`, a list, an object) is stored as Python's `str()` of
  it, as the person's own words.
- A rollback whose restore fails deletes the run directory that holds the only backup.
- `install --check` names another tool's hook entry by its first word, which can be a secret in a
  `NAME=value` prefix or inside a quoted command line.

## What Changes

- Record names and ledgers folders are compared under case folding, and a path that exists is
  spelled as the disk holds it.
- The judge picks this session's latest own or control reply from the words ledger, and judges it
  only when it has no proposal entry yet.
- The context scan finds the message by its id whatever record type carries it, and stops at the
  update's deadline.
- A sidecar answer whose `kind` is not a string is an abstention naming it.
- A form answer that is not a string stops the extraction with the unknown-format error.
- A rollback removes the run directory only after every file was restored.
- A hook entry is named by a program parsed with shell quoting, and never by a value: when no
  program is found it is named by the variable name before `=`, or by a fixed placeholder.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: records are told apart by case-folded names and ledgers paths, and an existing scope is
  spelled as the disk holds it.
- `delivery`: the judge picks its message from the ledger, a non-string answer kind is an
  abstention, and the context scan matches the record id alone and obeys the deadline.
- `extraction`: a form answer that is not text stops the run.
- `install`: a failed rollback keeps its backup, and the check names another tool's entry without
  printing any value of it.

## Impact

- Code: `src/symphron/record/config.py`, `src/symphron/record/registry.py`,
  `src/symphron/delivery/hook.py`, `src/symphron/delivery/judge.py`,
  `src/symphron/extraction/context.py`, `src/symphron/extraction/extract.py`,
  `src/symphron/install/install_run.py`, `src/symphron/install/entry_name.py`, `CHANGELOG.md`.
- Tests: new `tests/test_record_case.py`, `tests/test_judge_pick.py`,
  `tests/test_form_answer_types.py`, `tests/test_install_safety.py`.
- Formats: no ledger changes. Out of scope: the audit's Codex/Hermes question log and its
  should-fix findings, and the secret outlets and stalls of `secret-exits-stalls`.
