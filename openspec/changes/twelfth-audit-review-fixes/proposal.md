## Why

The independent review of `twelfth-audit-fixes` (diff `57d8719..0851916`, report at
`build/evidence/twelfth-audit-fixes/review.md`) found one Critical, two Important and six Minor
findings: `install --apply` and `--plan` still wrote to `$HOME` while the check read through
`HERMES_HOME`/`CODEX_HOME`; the private-chat projection changed without amending the delivery
spec; `hermes_chats` ignored malformed rows in unrelated sessions; `_sentence_end` skipped an
ellipsis before a capital; a truncated companion line broke `_judged`; a replaced record
reported the wrong `behind` on a replaying cursor; stale wording and unused names remained; and
the `.seen` companion had no tests.

## What Changes

- `install/install.py`, `install/check.py`, `install/inspect.py`: apply, plan, check and
  uninstall resolve hooks, blocks and skills through `entry_path`/`block_path`/`skill_path`;
  `target_home` accepts any of those targets under the install's home.
- `openspec/specs/delivery/spec.md`: the private-chat projection selects items as any
  projection does.
- `extraction/hermes_chats.py`: roles are checked across the whole store before filtering.
- `record/view.py`: `_sentence_end` strips leading dots; the unused `no_directory` parameter is
  removed.
- `extraction/incremental.py`: `read_seen` accepts only full-length hex marks.
- `delivery/sources.py`: a replaying cursor counts from its progress only while the record
  still matches it.
- `docs/en/guide.md`, `docs/zh/guide.md`: the header wording; `screen/__init__.py`: drop the
  unused `_SGR`; `inspect.skill_path` uses `SKILL_FOLDERS`.
- `tests/`: cover the `.seen` companion, the install paths under `HERMES_HOME`/`CODEX_HOME`,
  the ellipsis, a truncated companion line and the replay guard.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `delivery`: the Hermes private chat's projection selects items by applicability, directory
  and prompt as any projection does.

## Impact

Source, tests, the two guides and the delivery spec.
