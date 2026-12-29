## Why

The screen specification requires diagnostics on standard error through a structured logger, but
no product code writes a diagnostic record: the restored `screen/logs.py` exists for its tests
alone. A requirement no code exercises is dead policy. Several small residual notes from the
sixth-audit reviews also remain: `append(..., lock_held=True, wait=...)` ignores `wait`; `append`
accepts an alias for an entry whose `kind.key(entry)` is `None`; `split` reports a duplicate child
as "already exists" in the ledger; `destination list --limit 0` reports an empty ok listing; a
configuration fault is reported as "nothing changed" for list and show; and the offer-withdrawal
path of `wrap-up-actions-without-question` has no dedicated test.

## What Changes

- Retire the `Diagnostics are structured logs on standard error` requirement from the screen
  specification, delete `screen/logs.py`, its exports, the `configure_logging` call and its tests,
  and remove the diagnostics sentence from both guides.
- `append` refuses `wait` together with `lock_held` and refuses an alias for an entry whose
  `kind.key(entry)` is `None`.
- `split` says a child identifier is used twice rather than already exists when the same new
  identifier is given twice.
- `destination list` refuses `--limit 0`; list and show faults report "no listing was produced"
  and "nothing was printed".
- A test covers an earlier offer withdrawn by a later `wrap_up` call with actions and no `ask`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `screen`: the diagnostics logging requirement is removed; no product code logged a record.

## Impact

`src/symphron/screen/`, `src/symphron/cli.py`, `src/symphron/record/record.py`,
`src/symphron/record/destination_cli.py`, `src/symphron/record/item_cli.py`,
`src/symphron/record/item_write/commands.py`, `docs/en/guide.md`, `docs/zh/guide.md`, and tests.
