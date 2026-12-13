## Why

Since Change `local-time-in-projection`, released in `0.4.0`, the projection states its times in the host's local time with the UTC offset, so an agent no longer reports a UTC clock time as the person's. `symphron record status` was left out of that Change on purpose, and still prints the last ledger update and the last delivery as the hook stored them, in UTC (`2026-12-13T22:58:05Z`). A person on a host eight hours east of UTC reads a time that is eight hours off, or a date that is yesterday's, and an agent that copies the line into a report repeats the mistake the projection change removed.

## What Changes

- `symphron record status` states the time of the last ledger update and of the last delivery in the host's local time with its UTC offset, in the same form the projection uses (`2026-12-14 06:58:05+08:00`). A stored time the hook did not stamp is shown as stored.
- The hook's stamp form and the function that shows a stamp in local time move from the delivery hook to the record's registry, which already reads the status files and the delivery log; the hook and the status report both use them.
- `symphron record extend` prints the extended record with the same lines, so its two times change the same way; `install --check --json` puts the same report in its records, so its `update` and `delivery` fields carry the same form. The human form of `install --check` prints neither time.
- The files keep their times in UTC, unchanged.
- The guide says that the status report's times are the host's local time.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `record`: the status report states its times in the host's local time.

## Impact

- `src/symphron/record/registry.py` and `src/symphron/delivery/hook.py`.
- `tests/test_record_status.py`, a new module that takes the status tests out of `tests/test_record_in_force.py` and adds the new ones.
- `docs/en/guide.md` and `docs/zh/guide.md`: one clause each.
- No stored format changes; no new dependency; the Python range (`>=3.14,<3.15`) does not change.
